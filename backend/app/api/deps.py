"""Shared FastAPI dependencies and the process-wide async DB engine.

The engine/session factory live here; repositories receive an ``AsyncSession``
and own their short transactions. Routes/services never hold a session across
LLM or tool awaits (see engine/executor.py).
"""

from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from ..core.config import get_settings

settings = get_settings()

# One engine per process; connections are pooled, not transactions.
engine = create_async_engine(
    settings.database_url,
    pool_pre_ping=True,
    future=True,
    # Fail fast if the database is unreachable instead of hanging a request.
    connect_args={"timeout": 5},
)

async_session_factory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession]:
    """Yield a short-lived session and guarantee closure."""
    async with async_session_factory() as session:
        yield session
