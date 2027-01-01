# AI Agent Execution Engine

[![CI](https://github.com/r0hansng/ai_agent_execution_engine/actions/workflows/ci.yml/badge.svg)](https://github.com/r0hansng/ai_agent_execution_engine/actions/workflows/ci.yml)
![Python 3.13](https://img.shields.io/badge/python-3.13-black)
[![License: MIT](https://img.shields.io/badge/license-MIT-black)](LICENSE)

A framework-free, fully traced **AI harness / agent execution engine**. Users
configure agents (instructions, model, limits, allowed tools), submit tasks,
and a custom Python loop runs **LLM call → validation → permission check →
sandboxed tool execution → result → repeat** until a final answer or a stop
condition. Every execution, message, ordered trace step, token count, latency,
and safe error is persisted in PostgreSQL. The entire backend test suite runs
**offline** against a deterministic `FakeLLMProvider`.

> **Status:** Phases 00–09 complete. Backend **134 tests passing**, frontend
> lints and builds cleanly, and the full stack runs with no OpenAI key via a
> deterministic demo provider.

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

### Why these design choices?
- **No LangChain / LangGraph / CrewAI:** The core loop (`engine/orchestrator.py`) is plain, readable Python with zero FastAPI or SQLAlchemy imports — easy to test, trace, and explain.
- **No Redis / job queue in v1:** Synchronous `POST /api/v1/executions` with async I/O keeps the modular monolith simple while PostgreSQL stays the single source of truth.
- **Short DB transactions:** Sessions are never held open across LLM or tool calls; each read/write uses its own brief scope.

## Features

- 🔐 Email/password auth with **Argon2id** and JWT delivered via Bearer **and** an HttpOnly cookie.
- 🤖 Agent CRUD with model allow-list, iteration/timeout/token limits, and tool enablement.
- 🧠 Custom orchestration loop — **no LangChain/LangGraph/CrewAI** — with sequential multi-tool calls.
- 🧰 Safe built-in tools: `calculator` (no `eval`), `date_time` (IANA zones), `text_file_reader` (per-user sandbox).
- 🛡️ Guardrails: tool allow-list, Pydantic argument validation, deadlines, token budget, bounded retries, secret redaction, output truncation.
- 📜 Full trace: executions, ordered `execution_steps`, and `messages` in PostgreSQL.
- 🔁 Optional `Idempotency-Key` replay; concurrent runs stay isolated.
- 📊 Dashboard with real aggregates and recent runs.
- 🖥️ Minimal Next.js 16 UI: dashboard, agents, run, execution timeline, tools, docs.
- 🐳 Multi-stage non-root Docker images + dev and production Compose files.

## Tech stack (locked)

| Layer | Versions used |
| --- | --- |
| Python | 3.13.13 (uv-managed; `requires-python >=3.13,<3.16`) |
| FastAPI / Starlette / Uvicorn | 0.170.9 / 1.11.2 / 0.58.0 |
| Pydantic / pydantic-settings | 2.14.4 / 2.16.4 |
| SQLAlchemy / asyncpg / Alembic | 2.1.10 / 0.32.0 / 1.20.1 |
| openai SDK / PyJWT / argon2-cffi / structlog | 3.77.0 / 2.15.1 / 25.1.0 / 26.1.0 |
| PostgreSQL | 18.7 (`postgres:18`) |
| Node / pnpm | v26.13.0 / 11.9.0 (frontend targets Next 16) |
| Next.js / React / Tailwind / TypeScript | 16.5.3 / 19.3.1 / 4.3.3 / 5.9.3 |

Exact Python transitive versions are in `backend/uv.lock`; frontend versions in `frontend/pnpm-lock.yaml`.

## Repository layout

```text
backend/      FastAPI app, engine, tools, guardrails, LLM adapters, tests, Alembic
frontend/     Next.js 16 App Router UI (thin REST client)
docs/         Architecture, lifecycle, database, API, tool guide, deployment, ADRs
docker-compose.yml        Local PostgreSQL (+ optional backend profile)
docker-compose.prod.yml   Full-stack db + backend + frontend
.env.example  Environment template (copy to root .env)
```

## Quick start (clean clone)

Prerequisites: Docker (for PostgreSQL), [`uv`](https://docs.astral.sh/uv/),
Node 20.9+ with pnpm (`npm i -g pnpm`).

```bash
# 1) Environment
cp .env.example .env
#    Edit JWT_SECRET_KEY. If host port 5432 is busy, set POSTGRES_HOST_PORT=5433
#    and use port 5433 in DATABASE_URL/TEST_DATABASE_URL.

# 2) Database
docker compose up -d db

# 3) Backend
cd backend
uv sync
uv run alembic upgrade head
uv run python -m app.scripts.seed_demo      # optional demo user + Research Assistant
uv run uvicorn app.main:app --reload         # http://localhost:8000/docs

# 4) Frontend (new terminal)
cd frontend
pnpm install
pnpm dev                                     # http://localhost:3000
```

Open <http://localhost:3000>, register (or sign in with the seed user
`demo@example.com` / `DemoPass123!`), and run a task.

> **Port note:** this project's Compose publishes Postgres on
> `${POSTGRES_HOST_PORT:-5432}`. The development machine this was built on runs
> another PostgreSQL on host `5432`, so its local `.env` uses `5433`.

## Environment variables

See [`.env.example`](.env.example) for the full list. Key ones:

- `DATABASE_URL` / `TEST_DATABASE_URL` — async PostgreSQL URLs.
- `JWT_SECRET_KEY` — required strong secret in production; `JWT_*` claims config.
- `CORS_ORIGINS` — comma-separated explicit origins (credentials enabled).
- `LLM_PROVIDER` — `fake` (offline deterministic demo brain + tests) or `openai`.
- `OPENAI_API_KEY`, `OPENAI_DEFAULT_MODEL`, `ALLOWED_MODELS`.
- Guardrails: `MAX_AGENT_ITERATIONS_LIMIT`, `MAX_EXECUTION_TIMEOUT_SECONDS`,
  `MAX_TOOL_TIMEOUT_SECONDS`, `MAX_TOOL_OUTPUT_CHARS`, `MAX_TOKEN_BUDGET_LIMIT`.
- `TOOL_UPLOAD_DIR`, `MAX_UPLOAD_FILE_BYTES`.

## Testing

### Backend (offline; integration needs PostgreSQL)

```bash
cd backend
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

- Unit tests are pure/in-memory (security, lifecycle, tools, guardrails,
  orchestrator, mocked OpenAI SDK, demo provider).
- Integration tests run against a **real** `agent_engine_test` database; the
  session fixture runs `alembic upgrade head` and truncates tables per test.
  The root `tests/conftest.py` forces `DATABASE_URL` to the test DB and
  `LLM_PROVIDER=fake` before the app is imported.

### Frontend

```bash
cd frontend
pnpm lint
pnpm build
```

## Demo walkthroughs

### Demo A — normal multi-step calculation

1. Sign in and open **Agents → Research Assistant** (seeded with
   `calculator`, `date_time`, `text_file_reader`).
2. Open **Run Agent**, choose it, and submit:
   > What was the percentage increase from 80 to 100?
3. The engine calls `calculator` with
   `{"operation":"percentage_change","a":80,"b":100}`, gets `25`, and answers
   **“The result is 25.”** Open the execution to see the ordered timeline
   (`llm_call → tool_call → llm_call → final_response`).

### Demo B — add/show a tool contract

Follow [`docs/tool-development.md`](docs/tool-development.md) to add a
`word_count` tool without touching the orchestrator, restart the backend
(metadata syncs to `tools`), enable it on an agent, and call it. The tool's
JSON Schema appears in **Tools** and in the agent form.

### Demo C — controlled failure / safety trace

- Ask the Research Assistant to read `../../etc/passwd` (or any path escaping
  its sandbox). The file tool rejects the path; the trace records a
  `tool_error`/`guardrail_block` step with a safe message and no file contents.
- Stop the database or point the provider at a bad key to see a persisted
  `failed`/`timed_out` execution with a safe `error_code` and full step trace.

## Docker

```bash
# Dev database
docker compose up -d db

# Full production-style stack (requires JWT_SECRET_KEY in .env)
docker compose -f docker-compose.prod.yml up --build -d
docker compose -f docker-compose.prod.yml ps
curl http://localhost:8000/health/ready
```

The backend image runs migrations via `start.sh` when `RUN_MIGRATIONS=true`;
the frontend image serves the Next.js standalone build as a non-root user.
For a VPS with automatic HTTPS and same-origin `/api` routing, see
[`docs/deployment.md`](docs/deployment.md).

## Documentation

- [Architecture](docs/architecture.md)
- [Execution lifecycle](docs/execution-lifecycle.md)
- [Database design](docs/database-design.md)
- [API reference](docs/api-reference.md)
- [Tool development](docs/tool-development.md)
- [Deployment](docs/deployment.md)
- [Design decisions D-01…D-14](docs/design-decisions.md) and [ADRs](docs/decisions/)
- [Live progress / handoff](docs/continuity/STATUS.md)

## Security notes

- Passwords are hashed with Argon2id; JWTs use HS256 with `iss`/`aud`/`exp`/`sub`.
- Cross-user access returns **404** (never 403); every owner query filters by `user_id`.
- Tools receive no DB session or request; the file tool is confined per user.
- Secrets, SQL errors, and tracebacks are never returned to clients; trace
  previews are redacted and length-bounded.
