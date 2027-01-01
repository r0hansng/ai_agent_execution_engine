"""Integration-test fixtures: real PostgreSQL schema + HTTP client.

The database URL is already forced to ``agent_engine_test`` by the root
``tests/conftest.py`` before app import.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

# This file: backend/tests/integration/conftest.py -> parents[2] == backend.
_BACKEND_DIR = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session", autouse=True)
def _migrate_test_database() -> None:
    """Apply Alembic migrations to the test database once per session."""
    env = {**os.environ}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=_BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "Failed to migrate the test database.\n"
            f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )


@pytest_asyncio.fixture(autouse=True)
async def _truncate_all_tables() -> AsyncGenerator[None]:
    """Clean all tables before each test for perfect isolation."""
    # Imported here so env configuration is guaranteed to have run.
    import app.models  # noqa: F401  (ensure all models registered)
    from app.api.deps import engine
    from app.models import Base

    table_names = ", ".join(table.name for table in Base.metadata.sorted_tables)
    async with engine.begin() as connection:
        if table_names:
            await connection.execute(text(f"TRUNCATE TABLE {table_names} RESTART IDENTITY CASCADE"))
    yield


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient]:
    """An httpx async client driving the ASGI app in-process (no network)."""
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client
