# AGENTS.md — AI Agent Execution Engine

Persistent rules for every AI agent / human contributor. Keep this file under ~80 lines.

## Startup read order (every session)
1. This file (`AGENTS.md`).
2. `docs/continuity/STATUS.md` then `docs/continuity/HANDOFF.md`.
3. `git status` and `git log -n 5 --oneline`.
4. Read ONLY the active phase section of root `implementation.md` (the local master plan; gitignored and intentionally NOT committed, but present in this workspace).
5. Continue from the **Exact next action** in `HANDOFF.md`.

## What this is
A modular-monolith AI harness: users configure agents; `POST /api/v1/executions` runs a **custom, framework-free** bounded loop (LLM → validate → authorize → sandboxed tool → result → repeat). PostgreSQL is the source of truth. Tests run fully offline via `FakeLLMProvider`.

## Non-negotiable architecture rules
- **No** LangChain/LangGraph/CrewAI or any agent framework in `engine/`. No Redis/Celery/ARQ/MCP/multi-agent/shell-or-code-exec tools.
- **Never hold a DB transaction/session open across an LLM call or tool execution.** Use short `async with session_factory() as session:` scopes per read/write.
- `engine/orchestrator.py` imports ONLY from `llm/`, `tools/`, `guardrails/`, `observability/`, `core/exceptions.py`, and stdlib. **Zero FastAPI / SQLAlchemy imports.**
- Dependency direction: `api/ → services/ → repositories/ + engine/ + guardrails/`. Repositories contain queries only; models never leave the API (map to schemas).
- **No `eval()`/`exec()`** anywhere, especially tools.
- **Every user-owned query filters `user_id == current_user.id`;** missing OR cross-user resources return **404** (never 403).
- Never leak secrets, `OPENAI_API_KEY`, SQL errors, tracebacks, or Authorization headers to clients/logs. Use the `{code,message,request_id}` envelope.
- Schema changes ship as Alembic migrations (never manual DB edits). Create files when their phase starts — no empty placeholder modules.
- Phases 00→09 strictly in order; do not start N+1 until phase N's gate is green.

## Common commands (run from `backend/`)
```bash
uv sync                      # create .venv + install locked deps
uv run uvicorn app.main:app --reload
uv run ruff check .
uv run ruff format --check . # use `uv run ruff format .` to fix
uv run pytest                # full suite, offline (FakeLLMProvider)
uv run alembic upgrade head
uv run python -m app.scripts.seed_demo
```
Frontend (from `frontend/`, Phase 08+): `pnpm install`, `pnpm dev`, `pnpm lint`, `pnpm build`.

## Database on this machine
Host port **5433** → container 5432 (5432 is taken by another project). Credentials `agent_user:agent_pass`, dev DB `agent_engine`, test DB `agent_engine_test`. Start: `docker compose up -d db`.

## End-of-session protocol
Run the phase gate → update `docs/continuity/STATUS.md` → overwrite `docs/continuity/HANDOFF.md` → append to `docs/continuity/VERIFICATION.md` → add an ADR under `docs/decisions/` for non-obvious choices → conventional commit (`feat(phase-NN): ...`), tag `phase-NN` at checkpoints. Keep `implementation.md` gitignored (never commit it).
