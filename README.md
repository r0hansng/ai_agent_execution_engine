# AI Agent Execution Engine

A modular-monolith AI harness for configuring agents and running bounded,
fully-traced multi-step tasks with safe built-in tools. The execution engine is
**custom Python** (no LangChain/LangGraph/CrewAI), every run is persisted to
PostgreSQL, and the entire test suite runs offline against a deterministic
`FakeLLMProvider`.

> **Status:** Under active build — see [`docs/continuity/STATUS.md`](docs/continuity/STATUS.md)
> for the current phase and [`docs/implementation-plan.md`](docs/implementation-plan.md)
> for the full plan.

## Tech stack

- **Backend:** Python 3.13 · FastAPI · Pydantic v2 · SQLAlchemy 2.1 async · Alembic · asyncpg · Argon2id · PyJWT · openai v3 · structlog · uv
- **Database:** PostgreSQL 18
- **Frontend (Phase 08):** Next.js 16 (App Router) · React 19 · TypeScript · Tailwind CSS v4 · pnpm
- **Infra:** Docker / Docker Compose

## Quick start (development)

```bash
# 1. Start PostgreSQL (uses host port 5432, or 5433 via root .env)
docker compose up -d db

# 2. Configure environment
cp .env.example .env            # then edit DATABASE_URL / JWT_SECRET_KEY

# 3. Backend
cd backend
uv sync
uv run alembic upgrade head
uv run python -m app.scripts.seed_demo     # Phase 09: demo user + Research Assistant
uv run uvicorn app.main:app --reload       # http://localhost:8000/docs
```

Health checks:

```bash
curl http://localhost:8000/health/live
curl http://localhost:8000/health/ready
```

## Testing

```bash
cd backend
uv run pytest                     # unit + integration (integration needs PostgreSQL)
uv run ruff check . && uv run ruff format --check .
```

Unit tests are pure/in-memory and need no database or API key. Integration
tests run against a real PostgreSQL `agent_engine_test` database.

## Documentation

- Live progress: [STATUS](docs/continuity/STATUS.md) · [HANDOFF](docs/continuity/HANDOFF.md) · [VERIFICATION](docs/continuity/VERIFICATION.md)
- [Design decisions (D-01…D-14)](docs/design-decisions.md) · [ADRs](docs/decisions/)
- [Architecture](docs/architecture.md) (Phase 09)
- [Execution lifecycle](docs/execution-lifecycle.md) (Phase 09)
- [Database design](docs/database-design.md) (Phase 09)
- [API reference](docs/api-reference.md) (Phase 09)
- [Tool development](docs/tool-development.md) (Phase 09)
- [Deployment](docs/deployment.md) (Phase 09)
- [Architecture Decision Records](docs/decisions/)

## Security notes

- Passwords use Argon2id; JWTs are HS256 and delivered via Bearer header or an HttpOnly cookie.
- Tools never receive a database session or request object; the file tool is sandboxed per user.
- Secrets and tracebacks are never returned in API responses.
