"""Framework-free LLM <-> tool orchestration loop.

This module is intentionally pure Python: it depends only on the LLM
abstraction, tool registry/contract, guardrails, and engine state. It never
imports FastAPI, SQLAlchemy, or the OpenAI SDK. Persistence happens through
the :class:`TraceSink` callback so no database transaction is held across an
LLM/tool await.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from ..core.exceptions import (
    ExecutionTimeoutError,
    MaxIterationsExceededError,
    ToolArgumentValidationError,
    ToolNotAllowedError,
    UnknownToolError,
)
from ..guardrails.limits import ensure_time_remaining, ensure_token_budget, remaining_seconds
from ..guardrails.output_sanitizer import bound_tool_content, make_preview
from ..guardrails.retry import retry_async
from ..guardrails.tool_policy import validate_tool_call
from ..llm.base import BaseLLMProvider
from ..llm.errors import ProviderTimeoutError
from ..llm.schemas import LLMMessage
from ..tools.base import ToolContext
from ..tools.registry import ToolRegistry
from .lifecycle import ExecutionStatus
from .state import (
    AgentRunConfig,
    ExecutionOutcome,
    ExecutionState,
    StepRecord,
    TraceSink,
)

logger = logging.getLogger("app.engine.orchestrator")

#: Cap a single provider call even if the execution deadline is longer.
DEFAULT_LLM_CALL_TIMEOUT_SECONDS = 60.0
DEFAULT_MAX_LLM_RETRIES = 2
DEFAULT_MAX_TOOL_RETRIES = 1
DEFAULT_RETRY_BASE_DELAY = 0.25


def _elapsed_ms(start_perf: float) -> int:
    return max(0, int((time.perf_counter() - start_perf) * 1000))


def _safe_error_message(exc: BaseException) -> str:
    message = getattr(exc, "message", None)
    if isinstance(message, str) and message:
        return message
    # Never leak arbitrary exception internals to persisted/user-facing text.
    return "An internal execution error occurred."


class Orchestrator:
    """Runs one bounded agent execution against a scriptable provider."""

    def __init__(
        self,
        *,
        llm: BaseLLMProvider,
        registry: ToolRegistry,
        config: AgentRunConfig,
        tool_context: ToolContext,
        sink: TraceSink,
        max_output_chars: int = 8000,
        llm_call_timeout_seconds: float = DEFAULT_LLM_CALL_TIMEOUT_SECONDS,
        max_llm_retries: int = DEFAULT_MAX_LLM_RETRIES,
        max_tool_retries: int = DEFAULT_MAX_TOOL_RETRIES,
        retry_base_delay: float = DEFAULT_RETRY_BASE_DELAY,
    ) -> None:
        self.llm = llm
        self.registry = registry
        self.config = config
        self.tool_context = tool_context
        self.sink = sink
        self.max_output_chars = max_output_chars
        self.llm_call_timeout_seconds = llm_call_timeout_seconds
        self.max_llm_retries = max_llm_retries
        self.max_tool_retries = max_tool_retries
        self.retry_base_delay = retry_base_delay
        self.state: ExecutionState | None = None

    # ------------------------------------------------------------------ #
    # Public entry point
    # ------------------------------------------------------------------ #
    async def run(self, task: str) -> ExecutionOutcome:
        deadline = time.monotonic() + self.config.timeout_seconds
        state = ExecutionState(
            execution_id=self.tool_context.execution_id,
            user_id=self.tool_context.user_id,
            messages=[],
            deadline=deadline,
        )
        self.state = state

        await self._append(state, LLMMessage(role="system", content=self.config.system_prompt))
        await self._append(state, LLMMessage(role="user", content=task))

        for _iteration in range(1, self.config.max_iterations + 1):
            state.iteration = _iteration

            ensure_time_remaining(deadline)
            self._check_budget(state)

            response = await self._call_llm(state)

            state.llm_call_count += 1
            if response.input_tokens is not None:
                state.input_tokens += response.input_tokens
            if response.output_tokens is not None:
                state.output_tokens += response.output_tokens
            self._check_budget(state)

            assistant_message = LLMMessage(
                role="assistant",
                content=response.content,
                tool_calls=response.tool_calls,
            )
            await self._append(state, assistant_message)

            if response.is_final:
                if not response.content or not response.content.strip():
                    # Defensive: provider normally raises MalformedProviderResponse.
                    from ..llm.errors import MalformedProviderResponseError

                    raise MalformedProviderResponseError(
                        "The model returned an empty final response."
                    )

                await self.sink.record_step(
                    StepRecord(
                        step_type="final_response",
                        status="ok",
                        output_preview=make_preview(
                            {"content": response.content}, self.max_output_chars
                        ),
                    )
                )
                return ExecutionOutcome(
                    status=ExecutionStatus.COMPLETED,
                    final_output=response.content,
                    input_tokens=state.input_tokens,
                    output_tokens=state.output_tokens,
                    iteration_count=state.iteration,
                    llm_call_count=state.llm_call_count,
                    tool_call_count=state.tool_call_count,
                )

            # Sequential tool execution in the order returned (D-12).
            for tool_call in response.tool_calls:
                ensure_time_remaining(deadline)
                state.tool_call_count += 1
                await self._run_tool_call(state, tool_call)

        raise MaxIterationsExceededError(
            f"Agent reached the maximum of {self.config.max_iterations} iterations "
            "without producing a final answer."
        )

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _check_budget(self, state: ExecutionState) -> None:
        # Raises TokenBudgetExceededError; the executor maps it to a terminal
        # failed execution with the safe error code.
        ensure_token_budget(
            self.config.token_budget,
            state.input_tokens,
            state.output_tokens,
        )

    async def _append(self, state: ExecutionState, message: LLMMessage) -> None:
        state.messages.append(message)
        await self.sink.record_message(message)

    async def _append_tool_result(
        self, state: ExecutionState, call_id: str, tool_name: str, payload: Any
    ) -> None:
        content = bound_tool_content(payload, self.max_output_chars)
        await self._append(
            state,
            LLMMessage(
                role="tool",
                content=content,
                tool_call_id=call_id,
                tool_name=tool_name,
            ),
        )

    # ------------------------------------------------------------------ #
    # LLM call with per-call timeout + bounded retry
    # ------------------------------------------------------------------ #
    async def _call_llm(self, state: ExecutionState):
        start = time.perf_counter()

        async def operation():
            ensure_time_remaining(state.deadline)
            remaining = remaining_seconds(state.deadline)
            call_timeout = max(0.01, min(remaining, self.llm_call_timeout_seconds))
            try:
                return await asyncio.wait_for(
                    self.llm.generate(
                        model=self.config.model,
                        messages=state.messages,
                        tools=self.registry.schemas_for(self.config.enabled_tools),
                        timeout_seconds=call_timeout,
                    ),
                    timeout=call_timeout,
                )
            except TimeoutError as exc:
                if remaining_seconds(state.deadline) <= 0:
                    raise ExecutionTimeoutError(
                        "The model call exceeded the execution deadline."
                    ) from exc
                raise ProviderTimeoutError("The model call timed out.") from exc

        async def on_retry(exc: BaseException, attempt: int, delay: float) -> None:
            await self.sink.record_step(
                StepRecord(
                    step_type="retry",
                    status="retrying",
                    error_code=getattr(exc, "code", "PROVIDER_ERROR"),
                    error_message=f"Transient provider error; retry {attempt} scheduled.",
                )
            )

        try:
            response = await retry_async(
                operation,
                max_retries=self.max_llm_retries,
                base_delay=self.retry_base_delay,
                deadline=state.deadline,
                on_retry=on_retry,
            )
        except Exception as exc:
            await self.sink.record_step(
                StepRecord(
                    step_type="llm_call",
                    status="timed_out" if isinstance(exc, ExecutionTimeoutError) else "error",
                    error_code=getattr(exc, "code", "LLM_CALL_FAILED"),
                    error_message=_safe_error_message(exc),
                    duration_ms=_elapsed_ms(start),
                )
            )
            raise

        await self.sink.record_step(
            StepRecord(
                step_type="llm_call",
                status="ok",
                input_preview=make_preview(
                    {
                        "model": self.config.model,
                        "message_count": len(state.messages),
                        "last_role": state.messages[-1].role if state.messages else None,
                    },
                    self.max_output_chars,
                ),
                output_preview=make_preview(
                    {
                        "content": response.content,
                        "tool_calls": [
                            {"name": call.name, "arguments": call.arguments}
                            for call in response.tool_calls
                        ],
                        "input_tokens": response.input_tokens,
                        "output_tokens": response.output_tokens,
                    },
                    self.max_output_chars,
                ),
                duration_ms=_elapsed_ms(start),
            )
        )
        return response

    # ------------------------------------------------------------------ #
    # Tool call: validate -> execute (timeout/retry) -> trace -> feed back
    # ------------------------------------------------------------------ #
    async def _run_tool_call(self, state: ExecutionState, call) -> None:
        start = time.perf_counter()
        name = call.name

        # 1) Policy: existence + allowlist + argument validation.
        try:
            tool, arguments = validate_tool_call(
                registry=self.registry,
                enabled_tool_names=self.config.enabled_tools,
                tool_name=name,
                raw_arguments=call.arguments,
            )
        except ToolArgumentValidationError as exc:
            await self.sink.record_step(
                StepRecord(
                    step_type="guardrail_block",
                    status="blocked",
                    tool_name=name,
                    input_preview=make_preview(call.arguments, self.max_output_chars),
                    error_code=exc.code,
                    error_message=exc.message,
                    duration_ms=_elapsed_ms(start),
                )
            )
            # Feed a safe error back so the model may self-correct.
            await self._append_tool_result(state, call.call_id, name, {"error": exc.message})
            return
        except (UnknownToolError, ToolNotAllowedError) as exc:
            await self.sink.record_step(
                StepRecord(
                    step_type="guardrail_block",
                    status="blocked",
                    tool_name=name,
                    input_preview=make_preview(call.arguments, self.max_output_chars),
                    error_code=exc.code,
                    error_message=exc.message,
                    duration_ms=_elapsed_ms(start),
                )
            )
            # Unknown/disallowed calls terminate the run (D / ADR-0003).
            raise

        # 2) Execute with a per-tool timeout bounded by the deadline.
        async def execute_once():
            ensure_time_remaining(state.deadline)
            remaining = remaining_seconds(state.deadline)
            tool_timeout = max(0.01, min(tool.timeout_seconds, remaining))
            return await asyncio.wait_for(
                tool.execute(arguments, self.tool_context), timeout=tool_timeout
            )

        try:
            if tool.retry_safe:
                result = await retry_async(
                    execute_once,
                    max_retries=self.max_tool_retries,
                    base_delay=self.retry_base_delay,
                    deadline=state.deadline,
                )
            else:
                result = await execute_once()
        except TimeoutError as exc:
            if remaining_seconds(state.deadline) <= 0:
                await self.sink.record_step(
                    StepRecord(
                        step_type="tool_error",
                        status="timed_out",
                        tool_name=name,
                        error_code="EXECUTION_TIMEOUT",
                        error_message="Tool execution exceeded the execution deadline.",
                        duration_ms=_elapsed_ms(start),
                    )
                )
                raise ExecutionTimeoutError(
                    f"Tool '{name}' exceeded the execution deadline."
                ) from exc

            await self.sink.record_step(
                StepRecord(
                    step_type="tool_error",
                    status="timed_out",
                    tool_name=name,
                    error_code="TOOL_TIMEOUT",
                    error_message=f"Tool '{name}' timed out.",
                    duration_ms=_elapsed_ms(start),
                )
            )
            await self._append_tool_result(state, call.call_id, name, {"error": "Tool timed out."})
            return
        except Exception as exc:
            is_known = hasattr(exc, "code")
            if not is_known:
                logger.exception("tool_execution_failed tool=%s", name)
            message = _safe_error_message(exc)
            await self.sink.record_step(
                StepRecord(
                    step_type="tool_error",
                    status="error",
                    tool_name=name,
                    input_preview=make_preview(call.arguments, self.max_output_chars),
                    error_code=getattr(exc, "code", "TOOL_EXECUTION_ERROR"),
                    error_message=message,
                    duration_ms=_elapsed_ms(start),
                )
            )
            await self._append_tool_result(state, call.call_id, name, {"error": message})
            return

        # 3) Success trace + tool-result message.
        await self.sink.record_step(
            StepRecord(
                step_type="tool_call",
                status="ok",
                tool_name=name,
                input_preview=make_preview(call.arguments, self.max_output_chars),
                output_preview=make_preview(result, self.max_output_chars),
                duration_ms=_elapsed_ms(start),
            )
        )
        await self._append_tool_result(state, call.call_id, name, result)
