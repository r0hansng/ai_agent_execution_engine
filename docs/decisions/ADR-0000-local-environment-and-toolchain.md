# ADR-0000: Local environment, Python runtime, and configuration loading

- **Status:** Accepted
- **Date:** 2027-01-01
- **Phase:** 00

## Context

The workspace started empty on macOS (Apple Silicon). The system `python3` is
3.9.6 (too old for the target stack), while `uv 0.11.8`, Node 26, and Docker 29
are available. Host port `5432` is already bound by an unrelated local
PostgreSQL 17 container (`hookrelay-postgres`). A pre-provisioned
`postgres:18` container/volume for this project briefly existed on host port
`5433`; the container was removed but the named volume
`ai_agent_execution_engine_pgdata` (with `agent_engine` already initialized)
remained.

## Decisions

1. **Python 3.13.x via `uv`** for the project virtualenv and the Docker builder
   (`python:3.13-slim`). `requires-python = ">=3.13,<3.16"` keeps 3.14/3.15
   usable. Rationale: guaranteed prebuilt wheels for the C/Rust extensions and
   parity between macOS arm64 and Linux containers.
2. **Publish the project PostgreSQL on host port 5433** via
   `POSTGRES_HOST_PORT=5433` in the gitignored root `.env`; inside the Compose
   network it remains `db:5432`. The committed `.env.example` documents the
   canonical `5432`. Reuse the existing named volume
   `ai_agent_execution_engine_pgdata` (declared with an explicit `name:`).
3. **One root `.env` file.** `backend/app/core/config.py` resolves the repo-root
   `.env` by absolute path (independent of the current working directory); real
   environment variables still override it. Docker receives variables from the
   shell/Compose `environment:`.
4. **List settings use `NoDecode` + a CSV validator** so
   `CORS_ORIGINS=a,b` works in `.env` without JSON quoting.
5. **PostgreSQL 18 data mount is `/var/lib/postgresql`** (the parent of the
   versioned `18/docker` `PGDATA`), matching the official PG18 image layout.
6. The integration test database `agent_engine_test` is created by
   `docker/postgres/init/01-create-test-db.sql` on fresh volumes and was created
   manually on the pre-existing volume.

## Consequences

- `docker compose up -d db` is healthy and `GET /health/ready` returns 200
  against `localhost:5433`.
- Clean-clone users on a free 5432 need only copy `.env.example` to `.env`.
- The port deviation is machine-local and never changes the committed contract.
