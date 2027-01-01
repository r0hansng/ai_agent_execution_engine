# Database Design

PostgreSQL 18. All primary keys are UUIDs (`uuid4`); all timestamps are
`TIMESTAMPTZ` stored in UTC. Schema changes are managed exclusively by Alembic
(`backend/migrations/versions/0001..0003`).

## ER overview

```text
users 1───* agents *───* tools        (agent_tools association)
  │           │
  │           └──(SET NULL)──┐
  └──* executions 1───* execution_steps
                    1───* messages
```

## Tables

### `users`
| Column | Type | Notes |
| --- | --- | --- |
| id | UUID PK | default `uuid4` |
| email | VARCHAR(255) UNIQUE NOT NULL | stored stripped + lowercased; unique index `ix_users_email` |
| password_hash | TEXT NOT NULL | Argon2id |
| created_at / updated_at | TIMESTAMPTZ NOT NULL | UTC defaults + `onupdate` |

### `tools`
Registry-synced metadata; executable logic lives in Python.

| Column | Type | Notes |
| --- | --- | --- |
| id | UUID PK | |
| name | VARCHAR(100) UNIQUE NOT NULL | `calculator`, `date_time`, `text_file_reader` |
| description | TEXT NOT NULL | |
| input_schema | JSONB NOT NULL | JSON Schema for arguments |
| is_enabled | BOOLEAN NOT NULL DEFAULT true | |
| created_at / updated_at | TIMESTAMPTZ | |

### `agents`
| Column | Type | Notes |
| --- | --- | --- |
| id | UUID PK | |
| user_id | UUID FK→users ON DELETE CASCADE NOT NULL | ownership |
| name | VARCHAR(120) NOT NULL | |
| description | TEXT NOT NULL DEFAULT '' | |
| system_prompt | TEXT NOT NULL | |
| model | VARCHAR(100) NOT NULL | validated against `ALLOWED_MODELS` |
| max_iterations | INT NOT NULL DEFAULT 6 | 1..15 |
| timeout_seconds | INT NOT NULL DEFAULT 60 | 5..120 |
| token_budget | INT NULL | 100..50000 when set |
| is_enabled | BOOLEAN NOT NULL DEFAULT true | |
| created_at / updated_at | TIMESTAMPTZ | |

Index `ix_agents_user_id_created_at (user_id, created_at DESC)` supports the
owner-scoped, newest-first list.

### `agent_tools`
Composite PK `(agent_id, tool_id)`; both FKs `ON DELETE CASCADE`; extra
`created_at TIMESTAMPTZ`.

### `executions`
| Column | Type | Notes |
| --- | --- | --- |
| id | UUID PK | |
| user_id | UUID FK→users CASCADE NOT NULL | |
| agent_id | UUID FK→agents **SET NULL** NULL | preserves history after agent deletion (D-06) |
| agent_name_snapshot | VARCHAR(120) NOT NULL | copied at creation |
| task | TEXT NOT NULL | |
| status | VARCHAR(20) NOT NULL | queued/running/completed/failed/timed_out/cancelled |
| final_output | TEXT NULL | |
| started_at / finished_at | TIMESTAMPTZ NULL | |
| duration_ms | INT NULL | |
| input_tokens / output_tokens | INT NULL | NULL when provider omits usage |
| iteration_count / llm_call_count / tool_call_count | INT NOT NULL DEFAULT 0 | |
| error_code | VARCHAR(64) NULL | safe machine code |
| error_message | TEXT NULL | safe user-facing text only |
| idempotency_key | VARCHAR(128) NULL | D-13 |
| created_at | TIMESTAMPTZ NOT NULL | |

Indexes:
- `ix_executions_user_id_created_at (user_id, created_at DESC)`
- `ix_executions_agent_id_created_at (agent_id, created_at DESC)`
- `ix_executions_status (status)`
- **Partial unique** `uq_executions_user_idempotency (user_id, idempotency_key) WHERE idempotency_key IS NOT NULL`

### `execution_steps`
Ordered trace rows. Unique `uq_execution_steps_exec_seq (execution_id, sequence_number)`.

Columns: `id`, `execution_id` FK→executions CASCADE, `sequence_number INT`,
`step_type VARCHAR(32)`, `tool_name VARCHAR(100) NULL`, `status VARCHAR(20)`,
`input_preview JSONB NULL`, `output_preview JSONB NULL`, `started_at`,
`finished_at NULL`, `duration_ms NULL`, `error_code NULL`, `error_message NULL`.

### `messages`
Ordered conversation rows. Unique `uq_messages_exec_seq (execution_id, sequence_number)`.

Columns: `id`, `execution_id` FK CASCADE, `sequence_number INT`,
`role VARCHAR(16)` (system/user/assistant/tool), `content TEXT NULL`,
`tool_call_id VARCHAR(128) NULL`, `tool_name VARCHAR(100) NULL`,
`tool_calls_json JSONB NULL`, `created_at`.

## Index rationale

- Owner + created-at descending composite indexes back the dominant list
  queries and avoid a sort.
- `status` index supports filtered execution lists and dashboard aggregates.
- The partial unique index enforces idempotency only for requests that supply a
  key, so ordinary runs are unconstrained.
- Sequence unique constraints guarantee ordered, gap-free trace/message numbering.

## Retention & deletion

- Deleting an **agent** sets `executions.agent_id = NULL`; the
  `agent_name_snapshot` keeps the trace readable.
- Deleting an **execution** hard-deletes the row; `execution_steps` and
  `messages` cascade via foreign keys (D-07).
- Deleting a **user** cascades to agents, executions, steps, and messages.

## Migrations

```bash
cd backend
uv run alembic upgrade head      # apply
uv run alembic revision --autogenerate -m "..."   # add a change
uv run alembic check             # detect model/DB drift
```

The test database `agent_engine_test` is migrated automatically by the
integration fixture; never use SQLite (JSONB/UUID behavior differs, D-14).
