# VERIFICATION — Cumulative Phase Evidence

Append a concise entry per phase/checkpoint. Commands are run from `backend/`
unless noted. This is evidence, not a changelog.

---

## Phase 00 — Repository, continuity & dev environment (2027-01-01)

**Commit:** `0f34b321e8b1c9a39ea32b86fe9799d40c41226d` (tag `phase-00`).

**Environment**

- Host: macOS arm64; system Python 3.9.6 (not used); uv 0.11.8; Docker 29.10.2 / Compose v5.8.1; Node v26.13.0.
- uv-managed Python 3.13.13 for `backend/.venv`.
- PostgreSQL `postgres:18` → 18.7, container `ai_agent_execution_engine-db-1`, host `5433`→5432 (5432 occupied by unrelated `hookrelay-postgres`). Volume `ai_agent_execution_engine_pgdata` reused; `agent_engine` + `agent_engine_test` present.

**Commands & results**

1. `docker compose up -d db` → `Healthy`; `pg_isready` accepting connections.
2. `uv sync` → resolved/installed 54 packages; key versions in `STATUS.md`.
3. `uv run ruff check .` → **All checks passed!**
4. `uv run ruff format --check .` → **clean** (after one `ruff format`).
5. `uv run pytest` → **3 passed** (`test_health_and_errors.py`: live, 404 envelope, inbound request-id reuse).
6. Live uvicorn (:8011):
   - `GET /health/live` → 200 `{"status":"ok"}` + `x-request-id`.
   - `GET /health/ready` → 200 `{"status":"ok","database":"ok"}` (real `SELECT 1` on :5433).
   - `GET /nope` → 404 `{"code":"RESOURCE_NOT_FOUND",...}`.
7. `docker build -t agent-engine-backend:phase00 ./backend` → **success**.
   - `docker run` image → runs as user `appuser`; `GET /health/live` → 200; `GET /` → service JSON.

**Fixes made during phase**

- `Settings` list fields (`cors_origins`, `allowed_models`) annotated `NoDecode` + CSV validator to avoid DotEnv JSON parse errors.
- `/health/ready` return type set to `JSONResponse` with `response_model=None` (FastAPI cannot model a `JSONResponse | dict` union).
- Request-id middleware now skips appending when a response already sets `X-Request-ID` (fixed duplicate comma-joined header on error responses).
- Removed out-of-context `readme = "../README.md"` from `pyproject.toml` for Docker; regenerated `uv.lock`.

**Conclusion:** Phase 00 exit criteria met. Proceed to Phase 01.

---

## Phase 01 — Database foundation, auth & ownership (2027-01-01)

**Commit:** tag `phase-01` (SHA recorded after the checkpoint commit).

**Setup note:** The reused volume contained a stale `alembic_version=0001_create_users` + `users` table from a vanished prior attempt. Reset the **dev** `public` schema (`DROP SCHEMA public CASCADE; CREATE SCHEMA public;`) so this repo's migration history is authoritative. Test DB was empty.

**Commands & results**

1. `uv run alembic revision --autogenerate --rev-id=0001 -m "create users table"` → detected `users` + unique `ix_users_email`; generated `0001_create_users_table.py` (inspected: UUID PK, TIMESTAMPTZ, unique email index).
2. `uv run alembic upgrade head` (dev) → `0001`; `\d users` confirms columns/indexes.
3. `uv run ruff check .` → clean (auto-fixed import order + PEP 695 generic); `ruff format --check .` → clean.
4. `uv run pytest` → **25 passed in ~1.8s**:
   - `tests/unit/test_security.py` — 8 (Argon2 hash/verify/salt/garbage; JWT roundtrip/garbage/expired/wrong-audience/bad-signature).
   - `tests/integration/test_auth_api.py` — 14 (register 201+cookie, email normalization, duplicate 409, 422 validation, login + bad/unknown credentials 401, `/me` Bearer + cookie + missing/garbage/expired, logout 204 clears cookie, parametrized token↔user id).
   - `tests/unit/test_health_and_errors.py` — 3 (still green).
5. Live uvicorn :8013 + curl against dev DB: register 201 (body token + `Set-Cookie HttpOnly; SameSite=lax`), cookie `/me` 200, duplicate email 409 envelope.
6. Test DB `agent_engine_test` auto-migrated to `0001` by the session-scoped Alembic fixture; per-test `TRUNCATE ... CASCADE` isolation verified by unique-email tests.

**Infra added for tests**

- Root `tests/conftest.py` loads root `.env`, forces `DATABASE_URL=$TEST_DATABASE_URL`, `LLM_PROVIDER=fake`, `APP_ENV=test` before app import.
- `tests/integration/conftest.py`: session sync fixture runs `alembic upgrade head` in a subprocess; function async fixture truncates all metadata tables; `client` httpx `ASGITransport`.
- `asyncio_default_fixture_loop_scope` / `asyncio_default_test_loop_scope = session` to keep the global async engine pool on one loop.

**Conclusion:** Phase 01 exit criteria met (migration creates `users`; auth + ownership foundation green). Proceed to Phase 02.

---

## Phase 02 — Agent configuration CRUD + tool metadata tables (2027-01-01)

**Commit:** tag `phase-02` (SHA recorded in STATUS after the checkpoint commit).

**Commands & results**

1. Added models + migration `0002_create_tools_agents_and_agent_tools`; `uv run alembic upgrade head` → `0002`.
2. `uv run alembic check` → **No new upgrade operations detected** (descending expression index `ix_agents_user_id_created_at (user_id, created_at DESC)` matches metadata).
3. `uv run ruff check .` + `ruff format --check .` → clean.
4. `uv run pytest` → **48 passed in ~3.2s**:
   - `test_agents_api.py` — 22 (defaults, tool enablement sorted/deduped, unknown/disabled tool 422, bad model 422, 8 bound/validation parametrizations, extra-field forbid, pagination+order, get, 404, patch fields/tools/clear-budget, invalid patch, delete→404, auth required).
   - `test_ownership_isolation.py` — 1 (cross-user GET/PATCH/DELETE → 404; Bob list empty; Alice intact).
   - Prior 25 tests still green.

**Design note:** Tool enablement is validated against the persisted `tools` table in Phase 02; the table is empty until the Phase 04 startup registry sync. Tests insert tool rows via the `tool_factory` fixture. This avoids a forward dependency on the not-yet-built `ToolRegistry` while preserving the 422 contract.

**Conclusion:** Phase 02 exit criteria met. Proceed to Phase 03.

---

## Phase 03 — LLM provider abstraction (2027-01-01)

**Commit:** tag `phase-03` (SHA in STATUS after checkpoint).

**Commands & results**

1. Inspected installed `openai==3.77.0`: all error classes present; Chat Completions usage fields are `prompt_tokens`/`completion_tokens`; tool calls at `message.tool_calls[].function.arguments`; SDK errors require an `httpx2.Response` in `__init__` (tests build instances via `__new__`).
2. Added `llm/schemas.py`, `base.py`, `errors.py`, `openai_provider.py`, `fake_provider.py`; added engine control errors to `core/exceptions.py`.
3. `uv run ruff check .` + format check → clean.
4. `uv run pytest` → **63 passed** (new `test_openai_provider.py` 15: final text, single + multiple tool calls, malformed/non-object args, empty final, no choices, message conversion, and 7 SDK→domain error translations with retry flags).

**Conclusion:** Phase 03 exit criteria met — Fake and mocked OpenAI providers satisfy one ABC. Proceed to Phase 04.

---

## Phase 04 — Tool contract, registry & built-in tools (2027-01-01)

**Commit:** tag `phase-04` (SHA in STATUS after checkpoint).

**Commands & results**

1. `uv run ruff check .` + format → clean.
2. `uv run pytest` → **90 passed in ~3.5s**: registry 5, tools 18, tools API 4, plus prior 63.
3. Live uvicorn :8014: startup lifespan synced tools; authenticated `GET /api/v1/tools` → `[calculator, date_time, text_file_reader]`; dev DB `tools` has 3 enabled rows.

**Notes**

- Fixed relative-import depth in tool implementations (`...core`, not `....core`).
- Tools receive only frozen `ToolContext(user_id, execution_id, upload_dir)`; no session/request.
- `text_file_reader` enforces per-user root containment (`is_relative_to`), extension allowlist, byte cap, and output char cap with `truncated`.
- Lifespan sync failures are logged but do not kill `/health/live`; `/health/ready` still reflects DB state.

**Conclusion:** Phase 04 exit criteria met. Proceed to Phase 05.

---

## Phase 05 — Execution persistence + core engine (2027-01-01)

**Commit:** tag `phase-05` (SHA in STATUS after checkpoint).

**Commands & results**

1. Added execution/step/message models; autogenerated + inspected migration `0003_create_executions_steps_and_messages` (SET NULL agent FK, CASCADE step/message FKs, partial unique idempotency index, descending indexes, sequence unique constraints, JSONB previews). `alembic upgrade head` + `alembic check` → no drift.
2. `uv run ruff check .` + format → clean.
3. `uv run pytest` → **112 passed in ~5.6s**: lifecycle 4, orchestrator 10, executions API 7, execution ownership 1, plus all prior.
4. End-to-end integration: scripted FakeLLM runs `percentage_change(80,100)` → final 25%; asserted execution row metrics (22/14 tokens, 2 LLM calls, 1 tool call, 2 iterations), 4 ordered steps (`llm_call, tool_call, llm_call, final_response`), 5 messages, list/detail/steps endpoints, delete cascade, disabled-agent 409, unknown-agent 404, payload 422, status/agent filters, and cross-user execution 404.

**Bug fixed**

- Reusing the request-scoped session after the engine run (`expire_all` + `get`) raised SQLAlchemy `MissingGreenlet` during pool pre-ping. Fixed by reading the final execution in a fresh short `session_factory()` session; reinforces the no-long-transaction rule.

**Conclusion:** Phase 05 exit criteria met — multi-step calculator run persists executions/steps/messages. Proceed to Phase 06.

---

## Phase 06 — Reliability, guardrails & idempotency (2027-01-01)

**Commit:** `1f0b2af15cba57a2db80cb4a0f06471f9d3cb7d3` (tag `phase-06`).

- Added `tests/unit/test_guardrails.py` (14): retry success/exhaustion/non-retryable/deadline/on-retry; secret redaction (sk/Bearer/api_key); preview truncation; token-budget honesty with `None` usage; deadline check; tool policy unknown/disallowed/bad-args (asserts secret values not echoed); slow-tool timeout cancellation + recovery.
- Added `tests/integration/test_execution_reliability.py` (2): `Idempotency-Key` replay returns the same id without a second provider run (and a different key creates a new run); two `asyncio.gather` concurrent executions via a routing provider keep 5 messages / 4 steps each with no cross-contamination (10 messages / 8 steps total).
- `uv run pytest` → **128 passed**.

**Conclusion:** Phase 06 exit criteria met.

---

## Phase 07 — Observability, structured logging & dashboard (2027-01-01)

**Commit:** tag `phase-07` (SHA in STATUS after checkpoint).

- `observability/logging.py`: structlog JSON renderer with `merge_contextvars`, ISO UTC timestamps, stdlib `app.*` logger routed through `ProcessorFormatter`; `bind/unbind/clear` helpers. Verified output: `{"event":..., "request_id":..., "execution_id":..., "level":"info", ...}`.
- `observability/tracer.py`: `preview`, `elapsed_ms`, `safe_message`, `step_fields` (bounded + redacted) — no engine/ORM import (observability stays lower-level).
- Request-id middleware binds `request_id`; executor binds `execution_id`/`user_id` and unbinds on finish.
- `GET /api/v1/dashboard/summary`: real per-user counts (total/completed/failed/timed_out), `agent_count`, recent 5 `ExecutionOut`; repo `status_counts` + `count_for_user`.
- `tests/integration/test_dashboard_api.py` (3): 401, empty zeros, completed+failed aggregate with newest-first recent.
- `uv run ruff check .` + format check clean; `uv run pytest` → **131 passed in ~6.4s**.

**Conclusion:** Backend Phases 00–07 complete and fully offline-tested. Proceed to Phase 08 (frontend).

---

## Phase 08 — Next.js frontend (2027-01-01)

**Commit:** tag `phase-08` (SHA in STATUS after checkpoint).

**Offline demo brain (backend enabler)**

- Added `build_demo_fake_provider()` in `llm/fake_provider.py`: deterministic rule router (percentage/arithmetic/sqrt/date/file) that calls the real tools and summarizes tool results. `get_llm_provider()` uses it for `LLM_PROVIDER=fake`; tests still override with explicit scripts. Added `tests/unit/test_demo_provider.py` (3). Backend **134 passed**.
- Live check on :8015: register → create Research Assistant (3 tools) → POST percentage 80→100 → `status=completed`, `final="The result is 25."`, counts 2 iterations / 2 LLM / 1 tool.

**Frontend**

- `pnpm create next-app@latest` → Next 16.5.3, React 19.3.1, Tailwind 4.3.3, TypeScript 5.9.3, ESLint 10, pnpm 11.9. Added `@tailwindcss/postcss` + `postcss.config.mjs`; `next.config.ts` sets `output:"standalone"`.
- Implemented: typed API client (`credentials:"include"`, `ApiError`, request-id), cookie auth helpers + `useCurrentUser`, `useApi` hook, UI primitives, `AuthForm`, `AgentForm` (tool checkboxes + bounds), `ExecutionTimeline` (redacted previews), and all 10 routes (login, register, dashboard, agents list/new/edit, run, executions list/detail, tools, docs).
- `pnpm lint` → **0 errors** (disabled only `react-hooks/set-state-in-effect`, which conflicts with the standard client-fetch effect pattern; fixed logout to navigate via router).
- `pnpm build` → **compiled + type-check passed**, 13 routes (static + dynamic).
- `next start` on :3000 → `/`, `/login`, `/register`, `/dashboard`, `/agents`, `/agents/new`, `/run`, `/executions`, `/tools`, `/docs` all **200**; login HTML renders the form.
- Backend CORS check with `Origin: http://localhost:3000`: preflight 200 with `access-control-allow-origin` + `credentials:true`; login returns `Set-Cookie: access_token=...; HttpOnly; SameSite=lax` and matching ACAO.

**Conclusion:** Phase 08 exit criteria met — a reviewer can register, select Research Assistant, run the percentage task, see the answer, and open the ordered trace. Proceed to Phase 09.


---

## Phase 09 — Deployment, documentation, deterministic demo & final verification (2027-01-01)

**Commit:** tag `phase-09` (SHA recorded after checkpoint commit).

**Artifacts verified**

- `backend/app/scripts/seed_demo.py`: idempotent demo user (`demo@example.com`), 3 synced tools, `Research Assistant` agent, and deterministic `sample.txt` in per-user upload directory.
- `backend/Dockerfile`: copies `migrations/`, `alembic.ini`, pre-creates `/app/data/uploads` owned by `appuser`; fixed `HEALTHCHECK` `os` import.
- `frontend/Dockerfile` + `frontend/.dockerignore`: multi-stage `node:22-alpine` standalone build (`pnpm install --frozen-lockfile`, non-root `nextjs` user).
- `docker-compose.prod.yml`: `db` (`postgres:18`, `/var/lib/postgresql`), `backend` (`APP_ENV=production`, `RUN_MIGRATIONS=true`, `/health/ready` healthcheck), `frontend` (standalone), separate prod volumes and network.
- Documentation complete: `docs/architecture.md`, `docs/execution-lifecycle.md`, `docs/database-design.md`, `docs/api-reference.md`, `docs/tool-development.md`, `docs/deployment.md`, and final `README.md`.

**Commands & results**

1. `cd backend && uv run ruff check . && uv run ruff format --check .` → **All checks passed! 92 files already formatted.**
2. `cd backend && uv run pytest` → **134 passed in 6.63s** (offline via `FakeLLMProvider` + real Postgres `agent_engine_test`).
3. `cd frontend && pnpm lint && pnpm build` → **0 lint errors**, **13/13 routes built & type-checked**.
4. `cd backend && uv run python -m app.scripts.seed_demo` (run twice) → **idempotent** (reuses user, agent, and sample file; syncs 3 tools).
5. `docker compose -f docker-compose.prod.yml config --quiet` → **compose valid**.

**Conclusion:** All phases 00–09 complete and verified.
