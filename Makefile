.PHONY: help setup db backend frontend dev migrate seed test lint build check prod stop

help:
	@echo "Commands (run from repo root):"
	@echo "  make setup     Create .env (if missing), start DB, install deps, migrate, seed"
	@echo "  make dev       Start DB, backend (:8000), and frontend (:3000) together"
	@echo "  make db        Start PostgreSQL via Docker Compose"
	@echo "  make backend   Run FastAPI backend only (:8000)"
	@echo "  make frontend  Run Next.js frontend only (:3000)"
	@echo "  make migrate   Run Alembic migrations to head"
	@echo "  make seed      Seed demo user (demo@example.com / DemoPass123!) and agent"
	@echo "  make test      Run backend pytest suite (offline)"
	@echo "  make lint      Run Ruff (backend) and ESLint (frontend)"
	@echo "  make build     Build frontend for production"
	@echo "  make check     Run lint + test + build"
	@echo "  make prod      Run full stack via docker-compose.prod.yml"
	@echo "  make stop      Stop Docker Compose services"

setup:
	@test -f .env || cp .env.example .env
	docker compose up -d db
	cd backend && uv sync
	cd backend && uv run alembic upgrade head
	cd backend && uv run python -m app.scripts.seed_demo
	cd frontend && pnpm install

db:
	docker compose up -d db

backend:
	cd backend && uv run uvicorn app.main:app --reload --port 8000

frontend:
	cd frontend && pnpm dev

dev: db
	@echo "Starting backend on http://localhost:8000 and frontend on http://localhost:3000"
	@echo "Press Ctrl+C to stop both."
	@trap 'kill 0' INT TERM EXIT; \
		(cd backend && uv run uvicorn app.main:app --reload --port 8000) & \
		(cd frontend && pnpm dev) & \
		wait

migrate:
	cd backend && uv run alembic upgrade head

seed:
	cd backend && uv run python -m app.scripts.seed_demo

test:
	cd backend && uv run pytest

lint:
	cd backend && uv run ruff check . && uv run ruff format --check .
	cd frontend && pnpm lint

build:
	cd frontend && pnpm build

check: lint test build

prod:
	docker compose -f docker-compose.prod.yml up --build -d

stop:
	docker compose down
