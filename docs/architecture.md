# Architecture

The project is a **modular monolith**: one FastAPI process, one PostgreSQL
database, and strict internal module boundaries. There are no agent
frameworks, queues, Redis, or background workers in v1.

## Component diagram

```text
                         Browser (Next.js 16, React 19)
                          │  cookie + JSON (credentials: include)
                          ▼
   ┌──────────────────────────────────────────────────────────┐
   │                    FastAPI application                     │
   │  api/routes: auth · agents · tools · executions · dashboard│
   │      │                                                     │
   │      ▼                                                     │
   │  services: auth · agent · tool · execution · dashboard      │
   │      │            │                                         │
   │      ▼            ▼                                         │
   │ repositories   engine/ (orchestrator · executor · lifecycle)│
   │ (SQLAlchemy)      │  uses llm/ + tools/ + guardrails/       │
   │      │            ▼                                         │
   │      │      llm/ OpenAIProvider | FakeLLMProvider(demo)     │
   │      │      tools/ registry + calculator/date_time/file     │
   │      │      guardrails/ limits · policy · retry · sanitize  │
   │      ▼                                                     │
   │  models/ (SQLAlchemy 2 async ORM)                           │
   └───────────────┬──────────────────────────────────────────┘
                   ▼
              PostgreSQL 18 (users · agents · tools ·
              executions · execution_steps · messages)
```

## Module responsibilities

| Path | Responsibility |
| --- | --- |
| `app/api/routes/` | Thin HTTP handlers, request validation, dependencies. No agent logic. |
| `app/api/deps.py` | Async engine/session factory, `get_db`, `get_current_user`, `get_llm_provider`. |
| `app/api/errors.py` | Uniform `{code,message,request_id}` envelope, handlers, request-id ASGI middleware. |
| `app/services/` | Business logic and transactions; orchestrate repositories + engine. |
| `app/repositories/` | SQLAlchemy queries only. No HTTP/LLM logic. |
| `app/engine/` | Pure execution loop, state, lifecycle state machine, DB sink/executor. |
| `app/llm/` | Provider-neutral schemas/ABC, OpenAI adapter, scripted + demo fake. |
| `app/tools/` | Tool ABC, registry, and the three safe built-in tools. |
| `app/guardrails/` | Deadlines, token budget, tool policy, retry/backoff, redaction/previews. |
| `app/observability/` | Structured JSON logging and safe trace-step helpers. |
| `app/models/` | SQLAlchemy ORM models (never returned directly by routes). |
| `app/schemas/` | Pydantic request/response contracts. |
| `migrations/` | Alembic migrations (schema changes ship as migrations). |

## Dependency rules

```text
api → services → repositories → models
                 ↘ engine → llm/base · llm/schemas
                          → tools/base · tools/registry
                          → guardrails · observability
                          → core/exceptions
```

- `engine/orchestrator.py` imports **no FastAPI and no SQLAlchemy**. Persistence
  is behind the `TraceSink` protocol; `engine/executor.py` provides the
  database-backed sink.
- Routes return `schemas/`, never ORM objects.
- Every user-owned query filters by `user_id`; missing **or** foreign resources
  return `404`.

## Transaction discipline

No database transaction/session is held open across an LLM or tool `await`.

- Request handlers use one short request session (`get_db`) for CRUD.
- The execution service commits the `queued` row **before** running the engine.
- The executor and `DatabaseTraceSink` open a fresh
  `async with session_factory() as session: async with session.begin(): ...`
  for each status transition, message, and step write.
- The final execution row is read in another short session.

## Execution mode

`POST /api/v1/executions` runs the engine **synchronously inside the request**
(D-01). All I/O is async; the bounded loop and timeouts prevent runaway work.
The design keeps `async` so a queue/worker can be added later without changing
the engine.

## Frontend

The Next.js app is a **thin client**: it renders forms/tables/timelines and
calls the REST API. It contains no agent logic and stores no tokens in
`localStorage`; auth uses the HttpOnly cookie (Bearer header also supported for
tests/Swagger).
