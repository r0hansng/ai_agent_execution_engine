# syntax=docker/dockerfile:1

# ---------------------------------------------------------------------------
# Builder: install locked dependencies into /app/.venv using uv.
# ---------------------------------------------------------------------------
FROM python:3.13-slim AS builder

# uv is installed from PyPI to avoid an extra registry dependency.
RUN pip install --no-cache-dir uv==0.11.8

ENV UV_PROJECT_ENVIRONMENT=/app/.venv \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON=/usr/local/bin/python3 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Install dependencies first for better layer caching.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Copy application source. (Migrations/alembic.ini are added in Phase 01.)
COPY app ./app
COPY start.sh ./start.sh
RUN chmod +x ./start.sh

# ---------------------------------------------------------------------------
# Runtime: minimal non-root image.
# ---------------------------------------------------------------------------
FROM python:3.13-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:${PATH}" \
    PORT=8000

WORKDIR /app

RUN groupadd --system appuser \
    && useradd --system --gid appuser --home-dir /app --shell /usr/sbin/nologin appuser

COPY --from=builder --chown=appuser:appuser /app/.venv /app/.venv
COPY --from=builder --chown=appuser:appuser /app/app /app/app
COPY --from=builder --chown=appuser:appuser /app/start.sh /app/start.sh

# Phase 01 adds: COPY --from=builder --chown=appuser:appuser /app/migrations ./migrations
# and alembic.ini.

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=5 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:'+__import__('os').environ.get('PORT','8000')+'/health/live', timeout=3).status==200 else 1)"

CMD ["./start.sh"]
