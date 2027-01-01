# HANDOFF — Rolling Session Snapshot

> Overwrite at end of every session/phase.

**Updated:** 2027-01-01 · **Phase:** 07 VERIFIED → starting 08 (frontend) · **Branch:** `main`

## Backend status: Phases 00–07 complete — 131 tests passing

All backend endpoints live under `/api/v1`; health at `/health/live`,`/health/ready`; OpenAPI at `/docs`. Dev server: `cd backend && uv run uvicorn app.main:app --reload` (DB on host port 5433). CORS already allows `http://localhost:3000` with credentials.

## Exact API shapes the frontend consumes

- Auth (cookie `access_token` HttpOnly + JSON token):
  - `POST /api/v1/auth/register {email,password}` → 201 `{user:{id,email,created_at}, access_token, token_type, expires_in}` + Set-Cookie.
  - `POST /api/v1/auth/login` same body/response. `POST /auth/logout` →204. `GET /auth/me` → `{id,email,created_at}`.
- Agents: `GET /agents?page&page_size` → `{items:Agent[], meta:{page,page_size,total,total_pages}}`; `POST /agents`; `GET/PATCH/DELETE /agents/{id}`. Agent: `{id,name,description,system_prompt,model,max_iterations,timeout_seconds,token_budget,is_enabled,enabled_tools:string[],created_at,updated_at}`.
- Tools: `GET /tools` → `[{name,description,input_schema,timeout_seconds,retry_safe}]`; `GET /tools/{name}`.
- Executions: `POST /executions {agent_id,task}` (optional `Idempotency-Key` header) → **200** Execution; `GET /executions?page&page_size&status&agent_id`; `GET /executions/{id}`; `GET /executions/{id}/steps` → Step[]; `DELETE /executions/{id}` →204.
  - Execution: `{id,agent_id,agent_name_snapshot,task,status,final_output,started_at,finished_at,duration_ms,input_tokens,output_tokens,iteration_count,llm_call_count,tool_call_count,error_code,error_message,idempotency_key,created_at,usage:{input_tokens,output_tokens,total_tokens}}`.
  - Step: `{id,sequence_number,step_type,tool_name,status,input_preview:{truncated,preview}|null,output_preview:{...}|null,started_at,finished_at,duration_ms,error_code,error_message}`.
- Dashboard: `GET /dashboard/summary` → `{total_executions,completed_executions,failed_executions,timed_out_executions,agent_count,recent_executions:Execution[]}`.
- Errors: non-2xx body `{code,message,request_id}`; 401 when logged out; cross-user →404.

## PHASE 08 — build the Next.js app (pnpm, App Router, TS strict, Tailwind v4)

Environment has Node v26, pnpm 11.9. Create under `frontend/` (do NOT use create-next-app interactive; scaffold files directly + `pnpm add` to control versions, OR `pnpm create next-app@latest` with flags if non-interactive works). Target Next 16 / React 19 / Tailwind 4.

Files per plan: `src/lib/types.ts` (mirror shapes above), `src/lib/api-client.ts` (base URL from `NEXT_PUBLIC_API_BASE_URL` default `http://localhost:8000/api/v1`, `credentials:"include"`, JSON, throw typed `ApiError(code,message,status,requestId)`), `src/lib/auth.ts` (register/login/logout/me helpers + client-side user state; no localStorage tokens — cookie only).

Routes/groups:
- `src/app/(auth)/login/page.tsx`, `register/page.tsx` (forms, error envelope display, redirect `/dashboard`).
- `src/app/(dashboard)/layout.tsx` (fetch `/auth/me` client-side; if 401 redirect `/login`; sidebar nav: Dashboard, Agents, Run Agent, Executions, Tools, Docs; top bar with email + logout).
- `dashboard/page.tsx` (summary cards + recent table + empty state + CTA `/run`).
- `agents/page.tsx` (list, edit/delete, link new), `agents/new/page.tsx`, `agents/[agentId]/page.tsx` (same form component; tool checkboxes from `/tools`; model select from a constant list `gpt-4o-mini,gpt-4.1-mini,gpt-4o`; numeric bounds).
- `run/page.tsx` (agent select, task textarea, submit → POST, loading, final answer card + link to `/executions/{id}`).
- `executions/page.tsx` (table + status/agent filters + pagination), `executions/[executionId]/page.tsx` (metrics, final output, vertical step timeline rendering `output_preview.preview` in `<pre>`).
- `tools/page.tsx` (cards + JSON schema `<pre>`), `docs/page.tsx` (links to `/docs` (FastAPI), `/api/v1/...`, and repo docs).
- Add a root `src/app/layout.tsx`, `globals.css` with Tailwind v4 `@import "tailwindcss";`, `next.config.ts` with `output:"standalone"` and allowed dev origins if needed.

### Make the offline demo actually run (needed for Phase 08 checkpoint + Phase 09 Demo A)

The running server defaults to `LLM_PROVIDER=fake`, whose `FakeLLMProvider` is an empty FIFO and would fail a live run. Add a deterministic rule-based demo brain WITHOUT adding a new provider class: in `app/llm/fake_provider.py` add `build_demo_fake_provider()` returning a `FakeLLMProvider(default=<async callable>)` that inspects the message history:
- If last message is a `tool` result → return `final_response` summarizing the parsed tool JSON (e.g. `The result is <result>.`).
- If last message is `user`: detect percentage/increase (`\d+ ... \d+` with percent/increase) → `percentage_change`; arithmetic `a op b` → calculator; date/time/timezone → `date_time`; a filename ending .txt/.md/.csv/.json → `text_file_reader`; else a short final answer.
Then `app/api/deps.get_llm_provider` uses `build_demo_fake_provider()` when `settings.llm_provider=="fake"` (tests still override the dependency). Add a backend test for the demo brain (percentage 80→100 yields a calculator call then final) to keep coverage. This keeps "only OpenAI + Fake" and makes the UI E2E work with no key.

### Phase 08 gate

`pnpm lint` and `pnpm build` pass; backend 131 tests still green. Manual: start db+backend+`pnpm dev`, register, the seeded/created Research Assistant with calculator, run the 80→100 percentage task, see 25 and the timeline. Update STATUS/HANDOFF/VERIFICATION; commit `feat(phase-08): ...`; tag `phase-08`.

## PHASE 09 remainder (after 08)

- `app/scripts/seed_demo.py` (demo user `demo@example.com` / `DemoPass123!`, Research Assistant with 3 tools, sample file under `TOOL_UPLOAD_DIR/<demo-user-id>/sample.txt`); idempotent.
- `frontend/Dockerfile` + `.dockerignore`; `docker-compose.prod.yml` (db+backend+frontend, pgdata+uploads volumes, backend `RUN_MIGRATIONS=true` via start.sh, healthchecks, internal net); root docs (architecture, lifecycle, database, api-reference, tool-development, deployment) + final README with versions + Demo A/B/C.
- Final gates: backend `ruff check . && ruff format --check . && pytest`; frontend `pnpm lint && pnpm build`; prod compose build.

## Watchouts

- Cross-user → 404. Never render raw tracebacks; step previews are already redacted strings.
- Backend CORS + cookie: frontend dev on :3000 calls `http://localhost:8000` directly (cross-site localhost ports = different origin); `SameSite=Lax` cookie works for top-level? For fetch XHR with credentials and cross-origin (port differs), Lax cookies ARE sent on same-site requests; localhost:3000→localhost:8000 is same-site (same registrable domain "localhost") though cross-origin; SameSite=Lax allows cookies for same-site requests (site = eTLD+1, ports don't matter). CORS credentials + specific origin configured. Good.
- Keep `implementation.md` and `.env` uncommitted.
