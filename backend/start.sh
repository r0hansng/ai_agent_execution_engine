#!/usr/bin/env bash
# Container entrypoint. Respects platform-injected $PORT (Railway/Render/Fly).
# Set RUN_MIGRATIONS=true to run `alembic upgrade head` before serving.
set -euo pipefail

if [ "${RUN_MIGRATIONS:-false}" = "true" ]; then
  echo "[start.sh] RUN_MIGRATIONS=true -> applying Alembic migrations..."
  alembic upgrade head
fi

PORT="${PORT:-8000}"
echo "[start.sh] starting uvicorn on 0.0.0.0:${PORT}"
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT}"
