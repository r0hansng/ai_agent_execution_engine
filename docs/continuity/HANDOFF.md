# HANDOFF — Rolling Session Snapshot

> Overwrite at end of every session/phase.

**Updated:** 2027-01-01 · **Phase:** 08 VERIFIED → starting 09 (final) · **Branch:** `main`

## State

- Backend Phases 00–07 + offline demo brain complete: **134 pytest passed**, ruff clean.
- Frontend Phase 08 complete: `frontend/` Next 16.5.3 / React 19.3 / Tailwind 4.3 / TS 5.9; `pnpm lint` 0 errors; `pnpm build` 13 routes; `next start` all routes 200; CORS+cookie verified.
- Git tags: `phase-00` … `phase-08`. DB dev + test at Alembic `0003`; host Postgres port **5433** (5432 occupied by another project). Root `.env` gitignored.

## PHASE 09 checklist (remaining)

1. **Seed script** `backend/app/scripts/__init__.py` + `seed_demo.py` (run `uv run python -m app.scripts.seed_demo` from `backend/`):
   - Idempotent demo user `demo@example.com` / `DemoPass123!` (normalize email; if exists reuse).
   - Ensure the 3 tools exist (call `ToolService(session).sync_registry_to_db()`).
   - Idempotent agent named **Research Assistant** for that user (search by name+user; create if missing) with `calculator,date_time,text_file_reader`, model `gpt-4o-mini`, system prompt encouraging tool use, max_iterations 8, timeout 90.
   - Create sample file at `settings.upload_dir_resolved / str(demo_user.id) / "sample.txt"` (deterministic content) so text_file_reader works.
   - Print summary; commit.
2. **Frontend container**: `frontend/Dockerfile` (multi-stage: pnpm via corepack, `pnpm install --frozen-lockfile`, build with `NEXT_PUBLIC_API_BASE_URL` build arg, copy `.next/standalone` + static + public, non-root `nextjs` user, `node server.js` on `$PORT`/3000) and `frontend/.dockerignore` (node_modules, .next, etc.). Note standalone output needs `next.config` output standalone (set). Ensure `pnpm-lock.yaml` copied.
3. **`docker-compose.prod.yml`** at root: `db` (postgres:18, volume `pgdata` mounted `/var/lib/postgresql`, healthcheck), `backend` (build `./backend`, env DATABASE_URL=`...@db:5432/agent_engine`, `RUN_MIGRATIONS=true`, `APP_ENV=production`, strong `JWT_SECRET_KEY` from env with dev default ONLY for local compose? Production guard rejects placeholder/dev-only secrets; provide a compose `${JWT_SECRET_KEY:?set...}` or a documented `.env`; set `CORS_ORIGINS` to frontend origin e.g. `http://localhost:3000`; depends_on db healthy; volumes `uploads:/app/data/uploads`; port 8000; healthcheck), `frontend` (build `./frontend` with args `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1` for local full-stack; port 3000; depends backend). Named volumes `pgdata` (use a NEW prod name e.g. `aee_pgdata_prod` to avoid the dev volume) and `uploads`. Internal network.
   - IMPORTANT: backend production guard requires strong JWT secret and explicit CORS. For local prod-compose verification, supply a strong secret via root `.env` (already has a 64-char dev secret that does NOT start with `dev-only`? Current root .env secret is `dev_local_only_secret_...` — production guard only rejects len<32, contains "replace-with", or startswith "dev-only". `dev_local_only...` starts with "dev_local" not "dev-only", length >32, so it passes. Good, but compose should pass it explicitly.)
4. **Docs** under `docs/`: `architecture.md`, `execution-lifecycle.md`, `database-design.md`, `api-reference.md`, `tool-development.md`, `deployment.md`. Keep accurate to code (endpoints, tables, state machine, tool tutorial, compose/Caddy/PaaS). ADRs already in `docs/decisions/`; D-01..D-14 in `docs/design-decisions.md`.
5. **README.md** final: exact clean-clone steps (note host port conflict → set `POSTGRES_HOST_PORT`/DATABASE_URL), pinned versions, env table, test/lint/build commands, seed, Demo A (80→100 = 25), Demo B (add a tool per tool-development.md), Demo C (e.g. ask to read `../../etc/passwd` → guardrail/blocked or missing-file error trace; or stop provider → failed trace).
6. **Final gates**:
   - `cd backend && uv run ruff check . && uv run ruff format --check . && uv run pytest` (expect 134 passed).
   - `cd frontend && pnpm lint && pnpm build`.
   - Run seed against dev DB and a live offline Demo A via API/UI; optionally `docker compose -f docker-compose.prod.yml config` to validate YAML (full image build is slow; at minimum validate config and note).
7. Update STATUS (phase09 VERIFIED), HANDOFF (final), VERIFICATION; commit `feat(phase-09): seed, containers, docs and final verification`; tag `phase-09`.

## Key paths / gotchas

- Backend commands run from `backend/`; root `.env` is auto-loaded by `app/core/config.py` via absolute repo-root path.
- Integration tests auto-migrate `agent_engine_test`; never point them at dev DB.
- The frontend default API base is `http://localhost:8000/api/v1`; override with `NEXT_PUBLIC_API_BASE_URL` at build time.
- `implementation.md` and `.env` are gitignored — never commit.
- Do not break the 134 backend tests or the frontend build.
