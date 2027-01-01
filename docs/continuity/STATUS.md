# STATUS — AI Agent Execution Engine

> Single source of truth for progress. Keep under ~120 lines.
> Rolling details: [`HANDOFF.md`](HANDOFF.md) · evidence: [`VERIFICATION.md`](VERIFICATION.md)

## Current State

- **Active phase:** `PHASE 01 — Database Foundation, Auth & User Ownership`
- **Phase 00:** ✅ **VERIFIED** (all exit criteria pass; tag `phase-00`)
- **Next action:** Create `app/models/base.py` + `app/models/user.py`, async Alembic (`migrations/env.py`) + migration `0001_create_users`, then security/exceptions/user_repo/auth_service/deps/auth routes and auth tests.
- **Blocker:** None.
- **Machine note:** PostgreSQL is on host port **5433** (5432 taken by another project). Root `.env` already configured. DBs `agent_engine` + `agent_engine_test` exist.

## Phase Tracker

| Phase | Name | Status | Commit / Tag | Last gate result |
| --- | --- | --- | --- | --- |
| 00 | Repo, continuity & dev environment | ✅ VERIFIED | `0f34b32` · tag `phase-00` | ruff ✅ · pytest 3 passed ✅ · live/ready 200 ✅ · docker build/run ✅ |
| 01 | DB foundation, auth & ownership | ⏳ NOT_STARTED | — | — |
| 02 | Agent CRUD + tool metadata tables | ⏳ NOT_STARTED | — | — |
| 03 | LLM provider abstraction | ⏳ NOT_STARTED | — | — |
| 04 | Tool contract, registry, built-in tools | ⏳ NOT_STARTED | — | — |
| 05 | Execution persistence + core engine | ⏳ NOT_STARTED | — | — |
| 06 | Reliability, guardrails, idempotency | ⏳ NOT_STARTED | — | — |
| 07 | Observability + dashboard summary | ⏳ NOT_STARTED | — | — |
| 08 | Next.js frontend | ⏳ NOT_STARTED | — | — |
| 09 | Seed, prod compose, docs, final verify | ⏳ NOT_STARTED | — | — |

Status values: `NOT_STARTED` · `IN_PROGRESS` · `VERIFIED` · `BLOCKED`.

## Pinned Versions Snapshot (resolved in Phase 00)

- **Python:** 3.13.13 (uv-managed; `requires-python >=3.13,<3.16`); Docker `python:3.13-slim`
- **uv:** 0.11.8 · **PostgreSQL:** 18.7 (`postgres:18`, Compose)
- **Node:** v26.13.0 · **npm:** 11.20.0 · **pnpm:** 11.9.0 (frontend Phase 08)
- **Backend:** fastapi 0.170.9 · starlette 1.11.2 · uvicorn 0.58.0 · pydantic 2.14.4 · pydantic-core 2.50.5 · pydantic-settings 2.16.4 · sqlalchemy 2.1.10 · asyncpg 0.32.0 · alembic 1.20.1 · argon2-cffi 25.1.0 (+bindings 26.2.0) · pyjwt 2.15.1 · openai 3.77.0 · structlog 26.1.0 · httpx 0.29.0
- **Dev:** pytest 9.2.0 · pytest-asyncio 1.5.0 · ruff 0.17.8 · email-validator 2.4.0
- Exact transitive set: `backend/uv.lock` (54 packages).

## Key Commands

```bash
docker compose up -d db                      # Postgres on 5433 (this machine)
cd backend && uv sync
uv run uvicorn app.main:app --reload         # http://localhost:8000/docs
uv run ruff check . && uv run ruff format --check .
uv run pytest
uv run alembic upgrade head
```

## Last Handoff Note (Phase 00)

- Initialized git (`main`), root `.gitignore` (ignores `implementation.md`, `.env`, `.venv`, `node_modules`, `data/`), `.env.example` + working root `.env` (port 5433, `LLM_PROVIDER=fake`).
- Added `AGENTS.md`, `docs/implementation-plan.md` (committed copy), `docs/design-decisions.md` (D-01..D-14), `docs/decisions/ADR-0000`, and continuity docs.
- Built backend skeleton: `core/config.py` (NoDecode CSV lists + prod guards), `api/errors.py` (envelope + request-id ASGI middleware + handlers), `api/deps.py` (async engine/session factory), `api/routes/health.py` (`/health/live`,`/health/ready`), `main.py` (CORS + factory + lifespan).
- Verified: 3 unit tests pass; live+ready 200 (ready does real `SELECT 1` on 5433); `docker build` succeeds and image runs as non-root `appuser`.
- **Next:** Phase 01 — see `HANDOFF.md` exact file order and test plan.
