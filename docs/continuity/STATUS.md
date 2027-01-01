# STATUS — AI Agent Execution Engine

> Single source of truth for progress. Keep under ~120 lines.
> Rolling details: [`HANDOFF.md`](HANDOFF.md) · evidence: [`VERIFICATION.md`](VERIFICATION.md)

## Current State

- **Active phase:** `PHASE 08 — Minimal Next.js Frontend`
- **Phase 07:** ✅ **VERIFIED** (structured logs + tracer + dashboard; tag `phase-07`)
- **Next action:** Scaffold pnpm Next.js 16 + React 19 + Tailwind v4 app, typed API client (cookie auth), auth pages, dashboard/agents/run/executions/tools/docs screens.
- **Blocker:** None.
- **Machine note:** PostgreSQL host port **5433** (5432 taken). DBs at `0003`; dev `tools` seeded. Backend on :8000; CORS allows :3000. Root `.env` has `LLM_PROVIDER=fake` (default fake has no script; tests override).

## Phase Tracker

| Phase | Name | Status | Commit / Tag | Last gate result |
| --- | --- | --- | --- | --- |
| 00 | Repo, continuity & dev environment | ✅ VERIFIED | `0f34b32` · tag `phase-00` | ruff ✅ · 3 tests ✅ · live/ready 200 ✅ · docker build/run ✅ |
| 01 | DB foundation, auth & ownership | ✅ VERIFIED | `c3e5447` · tag `phase-01` | ruff ✅ · **25 passed** ✅ · `alembic upgrade head` ✅ · live auth flow ✅ |
| 02 | Agent CRUD + tool metadata tables | ✅ VERIFIED | `38e7074` · tag `phase-02` | ruff ✅ · **48 passed** ✅ · migration `0002` no-drift ✅ |
| 03 | LLM provider abstraction | ✅ VERIFIED | `c196b7c` · tag `phase-03` | ruff ✅ · **63 passed** (+15 provider) ✅ |
| 04 | Tool contract, registry, built-in tools | ✅ VERIFIED | `a0fd43b` · tag `phase-04` | ruff ✅ · **90 passed** (+27 tool/registry/tools-api) ✅ · live sync ✅ |
| 05 | Execution persistence + core engine | ✅ VERIFIED | `351d8a4` · tag `phase-05` | ruff ✅ · **112 passed** (+22 engine/execution) ✅ · migration `0003` no-drift ✅ |
| 06 | Reliability, guardrails, idempotency | ✅ VERIFIED | `1f0b2af` · tag `phase-06` | ruff ✅ · **128 passed** (+16 guardrail/reliability) ✅ |
| 07 | Observability + dashboard summary | ✅ VERIFIED | tag `phase-07` (sha in VERIFICATION) | ruff ✅ · **131 passed** (+3 dashboard) ✅ · JSON logs + tracer ✅ |
| 08 | Next.js frontend | ⏳ NOT_STARTED | — | — |
| 09 | Seed, prod compose, docs, final verify | ⏳ NOT_STARTED | — | — |

Status values: `NOT_STARTED` · `IN_PROGRESS` · `VERIFIED` · `BLOCKED`.

## Pinned Versions Snapshot (resolved in Phase 00)

- **Python:** 3.13.13 (uv; `requires-python >=3.13,<3.16`); Docker `python:3.13-slim`
- **uv:** 0.11.8 · **PostgreSQL:** 18.7 (`postgres:18`)
- **Node:** v26.13.0 · **npm:** 11.20.0 · **pnpm:** 11.9.0 (Phase 08)
- **Backend:** fastapi 0.170.9 · starlette 1.11.2 · uvicorn 0.58.0 · pydantic 2.14.4 · pydantic-core 2.50.5 · pydantic-settings 2.16.4 · sqlalchemy 2.1.10 · asyncpg 0.32.0 · alembic 1.20.1 · argon2-cffi 25.1.0 (+bindings 26.2.0) · pyjwt 2.15.1 · openai 3.77.0 · structlog 26.1.0 · httpx 0.29.0
- **Dev:** pytest 9.2.0 · pytest-asyncio 1.5.0 · ruff 0.17.8 · email-validator 2.4.0
- Exact transitive set: `backend/uv.lock` (54 packages).

## Key Commands

```bash
docker compose up -d db                      # Postgres on 5433 (this machine)
cd backend && uv sync
uv run alembic upgrade head                  # apply migrations to dev DB
uv run uvicorn app.main:app --reload         # http://localhost:8000/docs
uv run ruff check . && uv run ruff format --check .
uv run pytest                                # integration auto-migrates test DB
```

## Last Handoff Note (Phase 07)

- Phase 06 added guardrail unit tests + idempotency replay + `asyncio.gather` concurrency isolation (`1f0b2af`, **128 passed**).
- Phase 07 added `observability/logging.py` (structlog JSON + contextvars; request_id bound in middleware, execution/user in executor) and `observability/tracer.py` (redacted/bounded step-field builder).
- Added `GET /api/v1/dashboard/summary` (`DashboardService` + repo `status_counts`/`count_for_user` + recent 5) and `test_dashboard_api.py` (empty + completed/failed aggregates). Full suite **131 passed**, ruff/format clean.
- Backend Phases 00–07 are feature-complete. **Next:** Phase 08 frontend — see `HANDOFF.md` for the exact file/route plan and API shapes.
