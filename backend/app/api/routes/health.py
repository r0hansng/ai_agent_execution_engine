"""Liveness and readiness probes."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from ..deps import engine
from ..errors import current_request_id, error_body

router = APIRouter(tags=["health"])


@router.get("/health/live")
async def health_live() -> dict[str, str]:
    """Process liveness — never touches the database."""
    return {"status": "ok"}


@router.get("/health/ready", response_model=None)
async def health_ready() -> JSONResponse:
    """Readiness — verifies database connectivity with ``SELECT 1``."""
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except Exception:
        # Any connectivity failure is reported as 503 with the safe envelope.
        request_id = current_request_id()
        return JSONResponse(
            status_code=503,
            content=error_body(
                "SERVICE_UNAVAILABLE",
                "Database is unavailable.",
                request_id,
            ),
        )
    return JSONResponse(status_code=200, content={"status": "ok", "database": "ok"})
