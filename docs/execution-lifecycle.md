# Execution Lifecycle

## Status state machine

Defined once in `backend/app/engine/lifecycle.py`.

```text
                 ┌─────────┐
        create   │ queued  │
        ───────► │         │
                 └────┬────┘
                      │ queued → running
                      ▼
                 ┌─────────┐   completed   ┌───────────┐
                 │ running │──────────────►│ completed │ (terminal)
                 │         │   failed      └───────────┘
                 │         │──────────────►┌────────┐
                 │         │               │ failed │ (terminal)
                 │         │   timed_out   └────────┘
                 │         │──────────────►┌───────────┐
                 │         │               │ timed_out │ (terminal)
                 │         │   cancelled    └───────────┘
                 │         │──────────────►┌───────────┐
                 └─────────┘               │ cancelled │ (terminal)
                                           └───────────┘
```

`queued → cancelled` is also legal. Terminal states have no outgoing
transitions; `validate_transition` raises `InvalidStateTransitionError`
(HTTP 409) for illegal moves.

## Orchestration loop

`Orchestrator.run(task)` in `engine/orchestrator.py`:

1. Builds `ExecutionState` with `[system, user]` messages and a monotonic
   deadline `now + agent.timeout_seconds`. Both initial messages are persisted
   through the `TraceSink`.
2. For `iteration` in `1..agent.max_iterations`:
   1. Check remaining time (`ExecutionTimeoutError` if overdue) and token budget.
   2. Call the LLM through bounded retry (`retry_async`):
      - per-call timeout = `min(remaining, 60s)` via `asyncio.wait_for`;
      - retry only errors with `retryable=True` (rate limit, timeout,
        connection, 5xx) with exponential backoff + jitter, deadline-aware;
      - auth/config/request errors fail immediately.
   3. Record an `llm_call` step (duration, token usage, redacted preview) and
      accumulate totals; re-check the token budget.
   4. Append the assistant message (with tool calls) to state + sink.
   5. If `response.is_final` and content is non-empty, record
      `final_response` and return `ExecutionOutcome(COMPLETED, ...)`.
   6. Otherwise execute each requested tool call **sequentially** (D-12):
      - check deadline; increment tool-call count;
      - `validate_tool_call`: registered? allowed for agent? arguments valid?
      - unknown/disallowed tool → `guardrail_block` step + terminate
        (`UnknownToolError` / `ToolNotAllowedError`);
      - invalid arguments → `guardrail_block` step **and** feed a safe error
        tool message back so the model can self-correct;
      - execute with `asyncio.wait_for(min(tool.timeout, remaining))`; retry
        only when `tool.retry_safe`;
      - success → `tool_call` step + tool message; timeout/exception →
        `tool_error` step + safe error tool message (run continues).
3. If iterations are exhausted without a final answer →
   `MaxIterationsExceededError`.

## Persisted trace

- `messages`: ordered `system/user/assistant/tool` messages (assistant tool
  calls stored as JSON in `tool_calls_json`).
- `execution_steps`: ordered steps of types
  `llm_call · tool_call · tool_error · final_response · guardrail_block · retry`
  with status `ok · error · blocked · timed_out · retrying`, bounded/redacted
  JSON previews, durations, and safe error codes/messages.

## Terminal mapping (executor)

`ExecutionExecutor` catches every orchestrator exception and maps it:

| Exception | Status | `error_code` |
| --- | --- | --- |
| `ExecutionTimeoutError` | `timed_out` | `EXECUTION_TIMEOUT` |
| `MaxIterationsExceededError` | `failed` | `MAX_ITERATIONS_EXCEEDED` |
| `TokenBudgetExceededError` | `failed` | `TOKEN_BUDGET_EXCEEDED` |
| `ToolPermissionDeniedError` subclasses | `failed` | `UNKNOWN_TOOL` / `TOOL_NOT_ALLOWED` |
| `LLMProviderError` subclasses | `failed` | provider code (e.g. `PROVIDER_RATE_LIMIT`) |
| Anything else | `failed` | `EXECUTION_FAILED` (generic safe message; traceback only in logs) |

On success the row stores `final_output`, token totals, call/iteration counts,
`finished_at`, and `duration_ms`.

## Retry policy

- Provider calls: max 2 retries, base delay 0.25s, capped at 2s, jittered,
  and only while the execution deadline allows another attempt.
- Tools: retried only when `BaseTool.retry_safe is True` (the built-in tools are
  deterministic/read-only and marked safe).
- Every scheduled retry records a `retry` step.

## Token accounting honesty (D-09)

When the provider returns usage, prompt/completion tokens are accumulated and
stored. When usage is missing, columns stay `NULL` (never fabricated) and the
budget check treats missing usage as unmeasured rather than zero-over-budget.
