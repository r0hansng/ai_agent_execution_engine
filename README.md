# AI Agent Execution Engine

[![CI](https://github.com/r0hansng/ai_agent_execution_engine/actions/workflows/ci.yml/badge.svg)](https://github.com/r0hansng/ai_agent_execution_engine/actions/workflows/ci.yml)
![Python 3.13](https://img.shields.io/badge/python-3.13-black)
[![License: MIT](https://img.shields.io/badge/license-MIT-black)](LICENSE)

A backend-focused AI agent runner built without LangChain, LangGraph, or other agent frameworks. Users create agents with custom instructions, limits, and allowed tools, submit a task, and the backend runs a bounded loop:

1. Call the LLM with the conversation history and enabled tool schemas.
2. Validate any requested tool call against the agent's allow-list and Pydantic schema.
3. Run the tool with a timeout inside its sandbox.
4. Save the result and trace step to PostgreSQL and repeat until the model gives a final answer or hits a limit.

Everything is persisted in PostgreSQL, and all 134 backend tests run offline using a deterministic `FakeLLMProvider` so you don't need an OpenAI API key to test or demo the project.

## Why I built it this way

- **No agent frameworks:** The core loop in `backend/app/engine/orchestrator.py` is plain Python with no FastAPI or SQLAlchemy imports. That made it much easier to test edge cases, trace every step, and actually understand how tool-calling loops work.
- **No Redis or background queue yet:** Executions run synchronously in `POST /api/v1/executions` using async I/O. For a single-process v1, PostgreSQL is enough and avoids extra moving parts.
- **Short DB transactions:** Database sessions are never held open while waiting on an LLM call or tool execution. Each read/write uses its own short session.
- **Minimal UI:** The Next.js frontend is intentionally plain black-and-white and only calls the REST API. Most of the effort went into the backend engine, guardrails, persistence, and tests.

## Architecture

```mermaid
flowchart LR
  UI["Next.js 16 UI"] -->|REST + HttpOnly JWT| API["FastAPI (api/)"]
  API --> SVC["Services"]
  SVC --> REPO["Repositories"]
  REPO --> DB[("PostgreSQL 18")]
  SVC --> ENG["Orchestrator (engine/)"]
  ENG --> LLM["LLM Provider\n(OpenAI / Fake)"]
  ENG --> TOOLS["Tool Registry\n(calculator, date_time, file)"]
  ENG --> GUARD["Guardrails\n(limits, policy, retry, redaction)"]
```

## What's included

- **Auth:** Email/password signup and login with Argon2id hashing and HS256 JWTs (works with both `Authorization: Bearer` headers and an `HttpOnly` cookie).
- **Agent CRUD:** Create, edit, list, and delete agents with model allow-lists, max iterations, timeout, optional token budget, and enabled tools.
- **Built-in tools:**
  - `calculator` — explicit arithmetic ops and `percentage_change` (no `eval`).
  - `date_time` — current time with validated IANA timezones.
  - `text_file_reader` — reads `.txt`/`.md`/`.csv`/`.json` strictly inside the user's own upload directory.
- **Guardrails:** Tool allow-list checks, strict Pydantic argument validation (`extra="forbid"`), per-tool and overall timeouts, token budget enforcement, bounded retries with backoff, secret redaction, and truncated trace previews.
- **Tracing & history:** Ordered `execution_steps` and `messages` tables in PostgreSQL, plus structured JSON logs via `structlog`.
- **Idempotency:** Optional `Idempotency-Key` header on `POST /api/v1/executions`.
- **Web console:** Next.js 16 app with login/register, dashboard stats, agent forms, run screen, execution history, trace timeline, tool schema viewer, and docs page.
- **Docker:** Multi-stage non-root Dockerfiles plus dev and production Compose configs.

## Tech stack

| Layer | Versions |
| --- | --- |
| Python | 3.13.13 (managed with `uv`) |
| FastAPI / Starlette / Uvicorn | 0.170.9 / 1.11.2 / 0.58.0 |
| Pydantic / pydantic-settings | 2.14.4 / 2.16.4 |
| SQLAlchemy / asyncpg / Alembic | 2.1.10 / 0.32.0 / 1.20.1 |
| openai SDK / PyJWT / argon2-cffi / structlog | 3.77.0 / 2.15.1 / 25.1.0 / 26.1.0 |
| PostgreSQL | 18.7 (`postgres:18`) |
| Node / pnpm | 22+ / 11.9.0 |
| Next.js / React / Tailwind / TypeScript | 16.5.3 / 19.3.1 / 4.3.3 / 5.9.3 |

Exact locked dependencies are in `backend/uv.lock` and `frontend/pnpm-lock.yaml`.

## Repository layout

```text
backend/                  FastAPI app, engine, tools, guardrails, LLM adapters, tests, Alembic
frontend/                 Next.js 16 App Router UI (thin REST client)
docs/                     Architecture, lifecycle, database, API, tool guide, deployment, ADRs
docker-compose.yml        Local PostgreSQL (+ optional backend profile)
docker-compose.prod.yml   Full-stack db + backend + frontend
Makefile                  Run setup, dev, migrate, seed, tests, and lint from repo root
.github/workflows/ci.yml  GitHub Actions CI (Ruff, pytest, ESLint, Next.js build)
.env.example              Environment template (copy to root .env)
```

## Running locally

You need Docker, [`uv`](https://docs.astral.sh/uv/), and Node 20.9+ with `pnpm`.

The easiest way is from the repo root using `make` (no need to `cd` into subdirectories):

```bash
# First time only: creates .env (if missing), starts Postgres, installs deps,
# runs migrations, and seeds the demo user and agent.
make setup

# Run Postgres + backend (http://localhost:8000/docs) + frontend (http://localhost:3000)
make dev
```

Press `Ctrl+C` to stop both servers. If host port `5432` is already in use, set `POSTGRES_HOST_PORT=5433` in `.env` and use port `5433` in `DATABASE_URL` and `TEST_DATABASE_URL` before running `make setup` / `make dev`.

Other root commands (run `make help` for the full list):

```bash
make migrate   # apply Alembic migrations
make seed      # seed demo user + Research Assistant (idempotent)
make backend   # run only FastAPI (:8000)
make frontend  # run only Next.js (:3000)
make test      # run backend pytest suite
make lint      # run Ruff + ESLint
make build     # build Next.js production bundle
make check     # lint + test + build
make prod      # full stack via docker-compose.prod.yml
make stop      # stop Docker Compose services
```

Go to <http://localhost:3000> and sign in with the seeded demo account:

- **Email:** `demo@example.com`
- **Password:** `DemoPass123!`

By default `LLM_PROVIDER=fake` uses a deterministic demo provider so everything works offline. To use OpenAI instead, set `LLM_PROVIDER=openai` and add your `OPENAI_API_KEY` in `.env`.

## Environment variables

See [`.env.example`](.env.example) for the full list. The main ones are:

- `DATABASE_URL` / `TEST_DATABASE_URL` — async PostgreSQL connection strings.
- `JWT_SECRET_KEY` — signing secret (must be strong in production).
- `CORS_ORIGINS` — comma-separated allowed origins.
- `LLM_PROVIDER` — `fake` (default, offline) or `openai`.
- `OPENAI_API_KEY`, `OPENAI_DEFAULT_MODEL`, `ALLOWED_MODELS`.
- Limits: `MAX_AGENT_ITERATIONS_LIMIT`, `MAX_EXECUTION_TIMEOUT_SECONDS`, `MAX_TOOL_TIMEOUT_SECONDS`, `MAX_TOOL_OUTPUT_CHARS`, `MAX_TOKEN_BUDGET_LIMIT`.
- `TOOL_UPLOAD_DIR`, `MAX_UPLOAD_FILE_BYTES`.

## Tests and linting

Run from the repo root (unit tests need nothing; integration tests use `agent_engine_test` in PostgreSQL):

```bash
make test
make lint
make build
```

Or run everything together with `make check`.

## Quick demos

1. **Normal calculation:** Sign in, go to **Run Agent**, select **Research Assistant**, and submit *"What was the percentage increase from 80 to 100?"* It calls `calculator` with `{"operation":"percentage_change","a":80,"b":100}` and returns `25`. Open the trace to inspect each step (`llm_call -> tool_call -> llm_call -> final_response`).
2. **Adding a custom tool:** Follow [`docs/tool-development.md`](docs/tool-development.md) to subclass `BaseTool` and register it without touching `orchestrator.py`.
3. **Failure handling:** Ask the agent to read `../../etc/passwd`. The sandboxed file tool blocks the path traversal and records a safe error step with no file contents leaked.

## Running with Docker

```bash
# Dev database only
docker compose up -d db

# Full stack (requires JWT_SECRET_KEY in .env)
docker compose -f docker-compose.prod.yml up --build -d
curl http://localhost:8000/health/ready
```

For HTTPS / VPS / PaaS deployment notes, see [`docs/deployment.md`](docs/deployment.md).

## Docs

- [Architecture](docs/architecture.md)
- [Execution lifecycle](docs/execution-lifecycle.md)
- [Database design](docs/database-design.md)
- [API reference](docs/api-reference.md)
- [Tool development guide](docs/tool-development.md)
- [Deployment guide](docs/deployment.md)
- [Design decisions](docs/design-decisions.md) and [ADRs](docs/decisions/)

## Security notes

- Passwords are hashed with Argon2id; JWTs use HS256 with `iss`, `aud`, `exp`, and `sub`.
- All user-owned queries filter by `user_id`; missing or cross-user resources return `404` instead of `403`.
- Tools never receive a DB session or HTTP request; `text_file_reader` checks resolved path containment per user.
- Secrets, SQL errors, and tracebacks are never returned to clients or written unredacted to traces.

## License

[MIT](LICENSE)
