# HANDOFF — Rolling Session Snapshot

> Overwrite this file at the end of every session/phase. Do not append endlessly.

**Updated:** 2027-01-01 · **Phase:** 00 VERIFIED → starting 01 · **Branch:** `main`

## Completed in last session (Phase 00)

- Git initialized; `.gitignore`, root `.env.example`, working root `.env` (gitignored).
- `docker-compose.yml` (Postgres 18, healthcheck, PG18 mount `/var/lib/postgresql`, explicit volume `ai_agent_execution_engine_pgdata`, host port via `POSTGRES_HOST_PORT`), `docker/postgres/init/01-create-test-db.sql`.
- `backend/pyproject.toml` (exact-min pins, uv `package=false`, pytest-asyncio auto, ruff rules), `backend/uv.lock`, `.python-version=3.13`.
- `backend/Dockerfile` (multi-stage, non-root `appuser`, uv via pip), `.dockerignore`, `start.sh` (`$PORT`, optional `RUN_MIGRATIONS`).
- App skeleton: `app/main.py`, `app/core/config.py`, `app/api/errors.py`, `app/api/deps.py`, `app/api/routes/health.py`; package `__init__.py` files.
- `tests/unit/test_health_and_errors.py` (3 tests).
- Docs: `AGENTS.md`, `README.md` skeleton, `docs/implementation-plan.md`, `docs/design-decisions.md`, `docs/decisions/ADR-0000-...`, continuity trio.

## Verification run (exact)

- `docker compose up -d db` → container healthy; `agent_engine` + `agent_engine_test` present.
- `cd backend && uv sync` → 54 packages installed on Python 3.13.13.
- `uv run ruff check .` → All checks passed; `uv run ruff format --check .` → clean.
- `uv run pytest` → **3 passed**.
- Live server on :8011 → `/health/live` 200, `/health/ready` 200 `{"database":"ok"}` (real DB), unknown route → 404 envelope, inbound `X-Request-ID` reused.
- `docker build -t agent-engine-backend:phase00 ./backend` → success; ran image → user `appuser`, `/health/live` 200.
- Full evidence: `VERIFICATION.md`.

## Environment state

- Containers: `ai_agent_execution_engine-db-1` Up healthy (5433→5432). Other unrelated project containers also running (do not touch).
- Alembic: **not initialized yet** (Phase 01). No tables besides Postgres defaults.
- Root `.env` exists with dev secret + `LLM_PROVIDER=fake`; never commit it.
- Backend venv at `backend/.venv` (gitignored).

## Exact next action — PHASE 01 (in this order)

1. `app/models/base.py`: `Base(DeclarativeBase)`, `UUIDPrimaryKeyMixin` (uuid4 default), `TimestampMixin` (`created_at`/`updated_at` timezone-aware, `onupdate=utcnow`). Use a shared `utc_now()` helper.
2. `app/models/user.py`: `User` table `users` (email unique index lowercase, password_hash, timestamps). Import all models in `app/models/__init__.py` so Alembic autogenerate sees them.
3. Alembic: `backend/alembic.ini` (sqlalchemy.url blank/placeholder; set in env.py from settings), `migrations/env.py` async using `async_session_factory`/`settings.database_url` and `Base.metadata`; `migrations/script.py.mako`; generate `migrations/versions/0001_create_users.py` (prefer hand-written or autogenerate then inspect).
4. `app/core/exceptions.py`: `AppError(code,message,status_code,details?)` + subclasses (`AuthenticationError`, `InvalidCredentialsError`, `EmailAlreadyExistsError`, `ResourceNotFoundError`, `ConflictError`, `ValidationDomainError`, provider/tool/execution errors can be added in later phases — but define the base + auth/resource ones now). Register an `AppError` handler in `api/errors.py` that maps `status_code` and emits the envelope.
5. `app/core/security.py`: Argon2id `PasswordHasher` (hash/verify; map VerifyMismatchError→False), `create_access_token(subject, ...)` with exp/iat/iss/aud and `decode_access_token` raising a typed error.
6. `app/repositories/user_repo.py`: `get_by_id`, `get_by_email`, `add`/`create` (flush; caller commits). Keep queries only.
7. `app/services/auth_service.py`: register (normalize email, duplicate→`EmailAlreadyExistsError`, hash, create+commit), authenticate (verify; generic invalid credentials), issue token + cookie helpers.
8. `app/schemas/common.py` (ErrorResponse, maybe ORM model config), `app/schemas/auth.py` (`UserCreate` email+password min8, `UserOut`, `TokenResponse`).
9. `app/api/deps.py`: add `get_current_user` (Bearer first then cookie; decode; load user; 401 on any failure) and `CurrentUser` alias.
10. `app/api/routes/auth.py`: register 201 + set cookie; login 200 + cookie; logout 204 clear; me 200. Include router under `/api/v1/auth` in `main.py`.
11. Tests: `tests/unit/test_security.py` (hash/verify, JWT roundtrip + bad/expired/aud/iss); `tests/integration/conftest.py` (set `DATABASE_URL` to test DB BEFORE app import; create/drop schema per test or truncate; httpx `ASGITransport` + lifespan; override nothing — use real test DB); `test_auth_api.py` (register 201+cookie+token, duplicate 409, login, bad password 401, me with Bearer and cookie, no token 401, invalid token 401, logout).
12. Gate: `alembic upgrade head` on dev DB; run targeted tests; full `ruff` + `pytest`; update continuity; commit `feat(phase-01): ...`; tag `phase-01`.

## Watchouts / invariants

- **Never** hold a session open across LLM/tool awaits (matters from Phase 05).
- Cross-user access → **404**, not 403.
- Integration tests must hit `agent_engine_test`; conftest must set `DATABASE_URL` env before importing `app.*` (settings are cached).
- `pytest-asyncio` is in `auto` mode; async tests need no marker.
- The `RequestIDMiddleware` already de-duplicates the `X-Request-ID` header; keep it.
- Ruff selects `RUF` and `B`; FastAPI `Depends()` defaults are allowed via B008 ignore. Run `uv run ruff format .` before committing.
- Do not commit `implementation.md` or `.env`.
