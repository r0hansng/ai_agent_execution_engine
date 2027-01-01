# STATUS — AI Agent Execution Engine

> Single source of truth for progress. Keep under ~120 lines.
> Rolling details: [`HANDOFF.md`](HANDOFF.md) · evidence: [`VERIFICATION.md`](VERIFICATION.md)

## Current State

- **Active phase:** `PHASE 04 — Tool Contract, Registry & Safe Built-in Tools`
- **Phase 03:** ✅ **VERIFIED** (LLM abstraction + OpenAI adapter + fake; tag `phase-03`)
- **Next action:** Build `tools/base.py`, `tools/registry.py`, the three tools, startup metadata sync, tools service/route, and tool tests.
- **Blocker:** None.
- **Machine note:** PostgreSQL host port **5433** (5432 taken). DBs at `0002`. Root `.env` present (gitignored).

## Phase Tracker

| Phase | Name | Status | Commit / Tag | Last gate result |
| --- | --- | --- | --- | --- |
| 00 | Repo, continuity & dev environment | ✅ VERIFIED | `0f34b32` · tag `phase-00` | ruff ✅ · 3 tests ✅ · live/ready 200 ✅ · docker build/run ✅ |
| 01 | DB foundation, auth & ownership | ✅ VERIFIED | `c3e5447` · tag `phase-01` | ruff ✅ · **25 passed** ✅ · `alembic upgrade head` ✅ · live auth flow ✅ |
| 02 | Agent CRUD + tool metadata tables | ✅ VERIFIED | `38e7074` · tag `phase-02` | ruff ✅ · **48 passed** ✅ · migration `0002` no-drift ✅ |
| 03 | LLM provider abstraction | ✅ VERIFIED | tag `phase-03` (sha in VERIFICATION) | ruff ✅ · **63 passed** (+15 provider) ✅ |
| 04 | Tool contract, registry, built-in tools | ⏳ NOT_STARTED | — | — |
| 05 | Execution persistence + core engine | ⏳ NOT_STARTED | — | — |
| 06 | Reliability, guardrails, idempotency | ⏳ NOT_STARTED | — | — |
| 07 | Observability + dashboard summary | ⏳ NOT_STARTED | — | — |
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

## Last Handoff Note (Phase 03)

- Added `llm/schemas.py` (`ToolCall/LLMMessage/LLMResponse`), `llm/base.py` ABC, `llm/errors.py` (retryable provider hierarchy), `llm/openai_provider.py` (Chat Completions adapter, message/tool conversion, usage+request-id, full SDK error translation, SDK retries disabled), `llm/fake_provider.py` (FIFO scripted + call log + response builders).
- Added engine control errors to `core/exceptions.py` (timeout/max-iter/token-budget/tool permission).
- `tests/unit/test_openai_provider.py` — 15 tests with stub async client (text, 1/many tool calls, malformed JSON, empty final, no choices, message conversion, 7 error translations). Full suite **63 passed**.
- **Next:** Phase 04 — see `HANDOFF.md` for the tool contract, registry schema format, sandbox rules, and startup upsert.
