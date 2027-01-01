# Deployment Guide

The project ships two Compose files:

- `docker-compose.yml` — local development **PostgreSQL only** (plus an optional `backend` profile).
- `docker-compose.prod.yml` — full stack: `db`, `backend`, `frontend` with volumes, healthchecks, and a migration gate.

## Environment variables

Copy `.env.example` to `.env` at the **repository root**. The backend reads the
root `.env` automatically; Compose uses it for variable substitution.

Important values:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Async SQLAlchemy URL (`postgresql+asyncpg://…`) |
| `TEST_DATABASE_URL` | Integration-test database |
| `JWT_SECRET_KEY` | **Required in production**, ≥32 chars, not the example placeholder |
| `CORS_ORIGINS` | Comma-separated explicit origins (no `*` with credentials) |
| `COOKIE_SECURE` | Forced `true` when `APP_ENV=production` |
| `LLM_PROVIDER` | `openai` or `fake` (deterministic demo brain) |
| `OPENAI_API_KEY` | Required for `openai` |
| `NEXT_PUBLIC_API_BASE_URL` | Browser-facing API base (build-time for the frontend) |
| `TOOL_UPLOAD_DIR` | Sandboxed file root (mount a volume in prod) |

Production startup **refuses** an insecure JWT secret or wildcard CORS.

## Local development (clean clone)

```bash
# 1. Database (if host 5432 is free; otherwise set POSTGRES_HOST_PORT=5433 in .env)
docker compose up -d db

# 2. Backend
cd backend
uv sync
uv run alembic upgrade head
uv run python -m app.scripts.seed_demo     # optional demo user + agent + file
uv run uvicorn app.main:app --reload        # http://localhost:8000/docs

# 3. Frontend (new terminal)
cd frontend
pnpm install
pnpm dev                                    # http://localhost:3000
```

On this machine another PostgreSQL owns host `5432`, so the root `.env` uses
`POSTGRES_HOST_PORT=5433` and `DATABASE_URL` port `5433`.

## Full-stack Docker Compose (single VPS)

1. Install Docker + Compose.
2. Configure the root `.env` with a strong `JWT_SECRET_KEY`, e.g.
   `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
3. Build and start:

```bash
docker compose -f docker-compose.prod.yml up --build -d
docker compose -f docker-compose.prod.yml ps
curl http://localhost:8000/health/ready
```

The backend container runs `start.sh`, which applies `alembic upgrade head`
once because `RUN_MIGRATIONS=true`, then starts Uvicorn on `$PORT` (default
8000). Uploads persist in the `uploads_prod` volume; PostgreSQL data persists
in `pgdata_prod`.

> For multiple backend replicas, do **not** run migrations on every replica.
> Run `alembic upgrade head` as a one-shot release command, then set
> `RUN_MIGRATIONS=false` for the services.

## Recommended: Caddy reverse proxy (one origin)

To keep `SameSite=Lax` cookies simplest, serve the UI and API from one origin.
Example `Caddyfile`:

```caddy
your-domain.example {
    # API and health
    handle /api/* {
        reverse_proxy backend:8000
    }
    handle /health/* {
        reverse_proxy backend:8000
    }
    # Everything else -> Next.js
    handle {
        reverse_proxy frontend:3000
    }
}
```

Set `NEXT_PUBLIC_API_BASE_URL=https://your-domain.example/api/v1` for the
frontend build and `CORS_ORIGINS=https://your-domain.example` for the backend.
Caddy provisions and renews Let's Encrypt certificates automatically.

## PaaS (Railway / Render / Fly.io)

1. Provision a managed PostgreSQL 18 (or 16+).
2. **Backend service** from `backend/Dockerfile`:
   - Set `DATABASE_URL` (use the provider's async URL; convert
     `postgresql://` → `postgresql+asyncpg://` if needed).
   - Set `APP_ENV=production`, strong `JWT_SECRET_KEY`, explicit
     `CORS_ORIGINS` (the frontend URL), `LLM_PROVIDER=openai` +
     `OPENAI_API_KEY`, and `TOOL_UPLOAD_DIR=/data/uploads` with a persistent
     volume mounted there.
   - Release/pre-deploy command: `alembic upgrade head`.
   - The image honors platform `$PORT`.
3. **Frontend service** from `frontend/Dockerfile`:
   - Build arg/env `NEXT_PUBLIC_API_BASE_URL=https://<backend-domain>/api/v1`.
   - If frontend and API are on different subdomains, either proxy `/api/*`
     through one domain (recommended) or set `COOKIE_SAMESITE=none` with
     `COOKIE_SECURE=true` (cross-site cookies).

## Backups

- Database: `pg_dump` the `agent_engine` database on a schedule; in Compose:

```bash
docker compose exec db pg_dump -U agent_user agent_engine > backup_$(date +%F).sql
```

- Uploads: back up the `uploads_prod` volume (or `TOOL_UPLOAD_DIR`).
- Test restores periodically.

## Production checklist

- [ ] Strong unique `JWT_SECRET_KEY` (≥32 chars), not the example value.
- [ ] Explicit `CORS_ORIGINS` (no `*`), HTTPS termination enabled.
- [ ] `COOKIE_SECURE=true` (automatic under `APP_ENV=production`).
- [ ] `LLM_PROVIDER=openai` with a valid key (or intentionally `fake` for demos).
- [ ] Migrations applied; persistent volumes for Postgres and uploads.
- [ ] Backups configured for database and uploads.
- [ ] `/health/ready` used for container/orchestrator health checks.
- [ ] Logs shipped/retention configured; logs contain no secrets (redaction is applied to traces).
