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
