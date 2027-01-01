# API Reference

Base URL: `http://localhost:8000/api/v1` (health routes are at `/health/*`).
Interactive docs: `http://localhost:8000/docs`.

## Conventions

- Auth: `Authorization: Bearer <token>` **or** the HttpOnly `access_token`
  cookie. The auth dependency checks the header first, then the cookie.
- All errors use one envelope and an `X-Request-ID` response header:

```json
{ "code": "RESOURCE_NOT_FOUND", "message": "Agent not found.", "request_id": "req_..." }
```

- Status policy: `401` unauthenticated · `404` missing **or not owned** ·
  `422` validation · `409` duplicate/disabled/illegal transition · `500` safe
  generic message.
- List endpoints return `{ "items": [...], "meta": {page,page_size,total,total_pages} }`.

## Health (no auth)

| Method & path | Description |
| --- | --- |
| `GET /health/live` | Process liveness (no DB). `200 {"status":"ok"}` |
| `GET /health/ready` | Runs `SELECT 1`; `503` envelope if the DB is down |

## Auth

| Method & path | Status | Body / notes |
| --- | --- | --- |
| `POST /auth/register` | 201 | `{email,password}` → `{user,access_token,token_type,expires_in}` + Set-Cookie |
| `POST /auth/login` | 200 | same response; `401 INVALID_CREDENTIALS` on failure |
| `POST /auth/logout` | 204 | clears the cookie (auth optional) |
| `GET /auth/me` | 200 | `{id,email,created_at}` |

```bash
curl -c cookies.txt -X POST http://localhost:8000/api/v1/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"you@example.com","password":"Password123!"}'
curl -b cookies.txt http://localhost:8000/api/v1/auth/me
```

## Agents

| Method & path | Notes |
| --- | --- |
| `POST /agents` | 201; validates model allow-list, numeric bounds, tool names against the `tools` table |
| `GET /agents?page=1&page_size=20` | owner-scoped, newest first |
| `GET /agents/{id}` | 404 if missing/foreign |
| `PATCH /agents/{id}` | partial update; same validations |
| `DELETE /agents/{id}` | 204; executions keep `agent_name_snapshot` with `agent_id=NULL` |

Agent body:

```json
{
  "name": "Research Assistant",
  "description": "Optional summary",
  "system_prompt": "Use tools, then answer.",
  "model": "gpt-4o-mini",
  "max_iterations": 8,
  "timeout_seconds": 90,
  "token_budget": null,
  "is_enabled": true,
  "enabled_tools": ["calculator", "date_time", "text_file_reader"]
}
```

## Tools

| Method & path | Notes |
| --- | --- |
| `GET /tools` | `[{name,description,input_schema,timeout_seconds,retry_safe}]` |
| `GET /tools/{name}` | one tool; `404 RESOURCE_NOT_FOUND` if unknown |

## Executions

| Method & path | Status | Notes |
| --- | --- | --- |
| `POST /executions` | 200 | runs synchronously; body `{agent_id,task}`; optional `Idempotency-Key` header |
| `GET /executions?page&page_size&status&agent_id` | 200 | owner-scoped, filterable |
| `GET /executions/{id}` | 200 | execution summary + `usage` |
| `GET /executions/{id}/steps` | 200 | steps ordered by `sequence_number ASC` |
| `DELETE /executions/{id}` | 204 | hard delete cascading steps/messages |

Create a run:

```bash
curl -b cookies.txt -X POST http://localhost:8000/api/v1/executions \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-001' \
  -d '{"agent_id":"<agent-uuid>","task":"What is the percentage increase from 80 to 100?"}'
```

Execution object (excerpt):

```json
{
  "id": "...", "status": "completed",
  "final_output": "The result is 25.",
  "iteration_count": 2, "llm_call_count": 2, "tool_call_count": 1,
  "input_tokens": 22, "output_tokens": 14,
  "usage": {"input_tokens": 22, "output_tokens": 14, "total_tokens": 36},
  "duration_ms": 41, "error_code": null, "error_message": null
}
```

Step object (excerpt):

```json
{
  "sequence_number": 2, "step_type": "tool_call", "tool_name": "calculator",
  "status": "ok", "duration_ms": 3,
  "input_preview": {"truncated": false, "preview": "{\"operation\":\"percentage_change\",...}"},
  "output_preview": {"truncated": false, "preview": "{\"operation\":\"percentage_change\",\"result\":25}"}
}
```

## Dashboard

`GET /dashboard/summary` →

```json
{
  "total_executions": 12,
  "completed_executions": 10,
  "failed_executions": 1,
  "timed_out_executions": 1,
  "agent_count": 2,
  "recent_executions": [ /* last 5 Execution objects */ ]
}
```

## Common error codes

`UNAUTHORIZED` · `INVALID_CREDENTIALS` · `INVALID_TOKEN` ·
`EMAIL_ALREADY_EXISTS` · `RESOURCE_NOT_FOUND` · `VALIDATION_ERROR` ·
`AGENT_DISABLED` · `INVALID_STATE_TRANSITION` · `UNKNOWN_TOOL` ·
`TOOL_NOT_ALLOWED` · `INVALID_TOOL_ARGUMENTS` · `EXECUTION_TIMEOUT` ·
`MAX_ITERATIONS_EXCEEDED` · `TOKEN_BUDGET_EXCEEDED` ·
`PROVIDER_RATE_LIMIT` · `PROVIDER_TIMEOUT` · `PROVIDER_CONNECTION` ·
`PROVIDER_SERVER` · `PROVIDER_CONFIG` · `MALFORMED_PROVIDER_RESPONSE` ·
`INTERNAL_ERROR`.
