# Design Decisions (D-01 … D-14)

These defaults resolve ambiguities in the source requirements. They are settled
for v1 and should not be re-litigated without a new ADR in
[`docs/decisions/`](decisions/). Phase-specific narrative ADRs live there too.

| # | Decision Area | Choice for v1 | Rationale |
|---|---|---|---|
| D-01 | Execution mode | **Synchronous** `POST /api/v1/executions` (async Python I/O inside the handler) | Spec permits sync v1; avoids premature Redis/worker complexity while keeping `async` ready for future queuing. |
| D-02 | DB driver & ORM | **SQLAlchemy 2.x async (`asyncpg`) + Alembic** | Non-blocking I/O for LLM calls; clean short-lived `AsyncSession` transactions. |
| D-03 | `POST /auth/register` response | Returns **`201 Created`** with `{user, access_token, token_type, expires_in}` | Immediate sign-in removes an extra login step for demos and the UI. |
| D-04 | Password hashing | **Argon2id via `argon2-cffi`** | Modern standard; avoids deprecated `passlib` issues on Python 3.12+. |
| D-05 | JWT signing & transport | **PyJWT (HS256)** with `exp`, `iat`, `iss`, `aud`, `sub`. Returned in JSON body **and** set as an `HttpOnly`, `SameSite=Lax` cookie (`Secure` via env). Auth checks `Authorization: Bearer` first, then cookie. `POST /auth/logout` clears the cookie. | Bearer works for tests/Swagger; the cookie lets the Next.js UI avoid `localStorage`. |
| D-06 | Deleting an agent with past executions | `executions.agent_id` uses **`ON DELETE SET NULL`** + `executions.agent_name_snapshot VARCHAR(120) NOT NULL` | Preserves full historical trace visibility after agent deletion. |
| D-07 | Deleting an execution | `DELETE /api/v1/executions/{id}` **hard-deletes** execution and cascades to `execution_steps` and `messages`. | Matches the student-v1 data-retention guidance. |
| D-08 | LLM API & provider | Official `openai` SDK (`AsyncOpenAI`), **Chat Completions API** with tool calling. Default model `gpt-4o-mini`, validated against `ALLOWED_MODELS`. | Stable, well-supported, clean normalization to `LLMResponse` / `ToolCall`. |
| D-09 | Token budget when usage is missing | Enforce strictly when the provider returns token counts. If `None`, store `NULL`, log a warning, and do **not** fabricate counts. | Honesty rule: never claim unmeasured numbers. |
| D-10 | Demo seed data | Idempotent `python -m app.scripts.seed_demo` creating a demo user, a **Research Assistant** agent (`calculator`, `date_time`, `text_file_reader`), and a deterministic sample text file. | Repeatable recruiter demo and clean onboarding without polluting startup. |
| D-11 | Built-in tools | **`calculator`**, **`date_time`**, **`text_file_reader`**. (`web_search` deferred/optional.) | Deterministic, safe, zero-API-key; cover Demo A/B/C. |
| D-12 | Multiple tool calls in one LLM turn | **Sequential execution** in returned order; each call is its own `execution_step`. | Matches spec §7.3; simple, predictable traces. |
| D-13 | Idempotency on `POST /executions` | Optional `Idempotency-Key` header; nullable unique partial index `(user_id, idempotency_key)`. Replays return the existing execution. | High-value backend engineering touch; prevents duplicate runs. |
| D-14 | Test database | Unit tests use pure in-memory fakes (zero DB). Integration tests run against **real PostgreSQL** (Compose `db` or `TEST_DATABASE_URL`). | Avoids SQLite-vs-Postgres JSONB/UUID drift. |

## Environment-specific decisions (this machine)

- **Host PostgreSQL port = 5433.** Another local project already binds host
  `5432`; the Compose service still listens on `5432` inside the container
  network and is published on `${POSTGRES_HOST_PORT:-5432}` (set to `5433` in
  the gitignored root `.env`). The committed `.env.example` keeps the canonical
  `5432`. See [ADR-0000](decisions/ADR-0000-local-environment-and-toolchain.md).
- **Python runtime = 3.13.x** (provisioned by `uv`), not the system `3.9.6`.
  Chosen for first-class prebuilt wheels for `asyncpg`/`argon2-cffi`/
  `pydantic-core` across local macOS arm64 and the slim Linux image. The
  `requires-python` range still permits 3.14/3.15.
