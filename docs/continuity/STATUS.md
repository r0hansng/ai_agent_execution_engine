# STATUS — AI Agent Execution Engine

> Single source of truth for progress. Keep under ~120 lines.
> Rolling details: [`HANDOFF.md`](HANDOFF.md) · evidence: [`VERIFICATION.md`](VERIFICATION.md)

## Current State

- **Active phase:** `COMPLETE — All phases 00–09 VERIFIED`
- **Last completed:** `PHASE 09 — Deployment, Documentation, Deterministic Demo & Final Verification`
- **Next action:** Optional — run `docker compose -f docker-compose.prod.yml up --build -d` for a full-stack container run, or switch `LLM_PROVIDER=openai` with a live `OPENAI_API_KEY` for live LLM testing.
- **Blocker:** None.
- **Machine note:** PostgreSQL host port **5433** (5432 occupied by unrelated project). Dev & test DBs at Alembic `0003`; dev `tools` (3) and demo seed (`demo@example.com` / `Research Assistant`) present. Root `.env` and `implementation.md` are gitignored.

## Phase Tracker

| Phase | Name | Status | Commit / Tag | Last gate result |
| --- | --- | --- | --- | --- |
| 00 | Repo, continuity & dev environment | ✅ VERIFIED | `0f34b32` · tag `phase-00` | ruff ✅ · 3 tests ✅ · live/ready 200 ✅ · docker build/run ✅ |
| 01 | DB foundation, auth & ownership | ✅ VERIFIED | `c3e5447` · tag `phase-01` | ruff ✅ · **25 passed** ✅ · `alembic upgrade head` ✅ · live auth flow ✅ |
| 02 | Agent CRUD + tool metadata tables | ✅ VERIFIED | `38e7074` · tag `phase-02` | ruff ✅ · **48 passed** ✅ · migration `0002` no-drift ✅ |
| 03 | LLM provider abstraction | ✅ VERIFIED | `c196b7c` · tag `phase-03` | ruff ✅ · **63 passed** (+15 provider) ✅ |
| 04 | Tool contract, registry, built-in tools | ✅ VERIFIED | `a0fd43b` · tag `phase-04` | ruff ✅ · **90 passed** (+27 tool/registry/tools-api) ✅ · live sync ✅ |
| 05 | Execution persistence + core engine | ✅ VERIFIED | `351d8a4` · tag `phase-05` | ruff ✅ · **112 passed** (+22 engine/execution) ✅ · migration `0003` no-drift ✅ |
| 06 | Reliability, guardrails, idempotency | ✅ VERIFIED | `1f0b2af` · tag `phase-06` | ruff ✅ · **128 passed** (+16 guardrails/reliability) ✅ |
| 07 | Observability + dashboard summary | ✅ VERIFIED | `56eac4b` · tag `phase-07` | ruff ✅ · **131 passed** (+3 dashboard) ✅ |
| 08 | Next.js frontend | ✅ VERIFIED | `dbbae19` · tag `phase-08` | **134 passed** ✅ · `pnpm lint` 0 errors ✅ · `pnpm build` 13/13 ✅ |
| 09 | Seed, prod compose, docs, final verify | ✅ VERIFIED | tag `phase-09` | ruff ✅ · **134 passed** ✅ · `pnpm lint && pnpm build` ✅ · seed idempotent ✅ · compose valid ✅ |

Status values: `NOT_STARTED` · `IN_PROGRESS` · `VERIFIED` · `BLOCKED`.

## Pinned Versions Snapshot

- **Python:** 3.13.13 (uv; `requires-python >=3.13,<3.16`); Docker `python:3.13-slim`
- **uv:** 0.11.8 · **PostgreSQL:** 18.7 (`postgres:18`)
- **Node:** v26.13.0 · **npm:** 11.20.0 · **pnpm:** 11.9.0
- **Backend:** fastapi 0.170.9 · starlette 1.11.2 · uvicorn 0.58.0 · pydantic 2.14.4 · pydantic-core 2.50.5 · pydantic-settings 2.16.4 · sqlalchemy 2.1.10 · asyncpg 0.32.0 · alembic 1.20.1 · argon2-cffi 25.1.0 · pyjwt 2.15.1 · openai 3.77.0 · structlog 26.1.0 · httpx 0.29.0
- **Dev:** pytest 9.2.0 · pytest-asyncio 1.5.0 · ruff 0.17.8 · email-validator 2.4.0
- **Frontend:** next 16.5.3 · react 19.3.1 · tailwindcss 4.3.3 · typescript 5.9.3 · eslint 10
- Exact transitive sets: `backend/uv.lock` and `frontend/pnpm-lock.yaml`.

## Key Commands

```bash
docker compose up -d db                      # Postgres on 5433 (this machine)
cd backend && uv sync
uv run alembic upgrade head                  # apply migrations to dev DB
uv run python -m app.scripts.seed_demo       # idempotent demo user + Research Assistant
uv run uvicorn app.main:app --reload         # http://localhost:8000/docs
uv run ruff check . && uv run ruff format --check .
uv run pytest                                # integration auto-migrates test DB
cd frontend && pnpm lint && pnpm build       # Next.js 16 lint + standalone build
docker compose -f docker-compose.prod.yml config --quiet
```

## Last Handoff Note (Phase 09 — Complete)

- Verified idempotent demo seed (`backend/app/scripts/seed_demo.py`), production containerization (`backend/Dockerfile` with migrations/alembic/uploads, `frontend/Dockerfile` standalone non-root, `docker-compose.prod.yml`), full documentation (`docs/{architecture,execution-lifecycle,database-design,api-reference,tool-development,deployment}.md`), and final `README.md`.
- Gates green: `ruff check` + `ruff format --check` (92 files), `pytest` (**134 passed in 6.63s**), `pnpm lint` (0 errors), `pnpm build` (13/13 routes), `seed_demo` run twice cleanly, `docker compose -f docker-compose.prod.yml config --quiet` valid.
- Cleaned duplicate rows in `STATUS.md` and recorded exact tag SHAs for `phase-00` through `phase-08`.
- `implementation.md` and `.env` remain gitignored and uncommitted.
