# STATUS — AI Agent Execution Engine

> Single source of truth for progress. Keep under ~120 lines.
> Rolling details: [`HANDOFF.md`](HANDOFF.md) · evidence: [`VERIFICATION.md`](VERIFICATION.md)

## Current State

- **Active phase:** `PHASE 09 — Seed, Prod Compose, Docs & Final Verification`
- **Phase 08:** ✅ **VERIFIED** (Next 16 UI builds/lints/serves all routes; tag `phase-08`)
- **Next action:** Seed demo script + sample file, frontend Dockerfile/.dockerignore, docker-compose.prod.yml, six docs + final README, run all gates and Demo A/B/C.
- **Blocker:** None.
- **Machine note:** PostgreSQL host port **5433** (5432 taken). DBs at `0003`; dev `tools` seeded. Backend :8000 (CORS allows :3000); frontend dev/prod on :3000. Root `.env` has `LLM_PROVIDER=fake` with a deterministic demo brain (live runs work offline).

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
| 08 | Next.js frontend | ✅ VERIFIED | tag `phase-08` (sha in VERIFICATION) | `pnpm lint` 0 errors · `pnpm build` 13 routes ✅ · serve 200 ✅ · CORS/cookie ✅ |
| 09 | Seed, prod compose, docs, final verify | ⏳ IN_PROGRESS | — | — |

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

## Last Handoff Note (Phase 08)

- Added deterministic offline demo brain (`build_demo_fake_provider`) so live runs work with no key; deps uses it for `LLM_PROVIDER=fake`; 3 demo tests (**134 backend passing**). Verified live: 80→100 percentage run completes with result 25 and 2/2/1 counts.
- Scaffolded `frontend/` (Next 16.5.3 Turbopack, React 19.3, Tailwind 4.3 via `@tailwindcss/postcss`, TS 5.9, pnpm). Built full thin-client UI: typed `lib/{types,api-client,auth,use-api,format,constants}`; `components/{ui,AuthForm,AgentForm,ExecutionTimeline}`; routes login/register, dashboard, agents list/new/[id], run, executions list/[id], tools, docs; cookie auth + sidebar gate.
- Gate: `pnpm lint` → 0 errors (one opinionated `react-hooks/set-state-in-effect` rule disabled in `eslint.config.mjs` for the client-fetch pattern); `pnpm build` → 13 routes; `next start` serves all pages 200; backend CORS preflight + HttpOnly SameSite=Lax cookie verified for Origin :3000.
- **Next:** Phase 09 — see `HANDOFF.md` (seed script, frontend Dockerfile, prod compose, docs, README, final gates + Demo A/B/C).
