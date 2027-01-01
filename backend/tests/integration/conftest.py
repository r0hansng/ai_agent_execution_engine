"""Integration-test fixtures: real PostgreSQL schema + HTTP client + factories.

The database URL is already forced to ``agent_engine_test`` by the root
``tests/conftest.py`` before app import.
"""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

# This file: backend/tests/integration/conftest.py -> parents[2] == backend.
_BACKEND_DIR = Path(__file__).resolve().parents[2]

DEFAULT_PASSWORD = "Password123!"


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


@pytest.fixture
def make_user() -> Callable[..., Awaitable[tuple[dict[str, str], dict[str, Any]]]]:
    """Register a user through the API and return (auth headers, user body)."""

    async def _make(
        client: AsyncClient,
        *,
        email: str | None = None,
        password: str = DEFAULT_PASSWORD,
    ) -> tuple[dict[str, str], dict[str, Any]]:
        email = email or f"user-{uuid.uuid4().hex[:10]}@example.com"
        response = await client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password},
        )
        assert response.status_code == 201, response.text
        body = response.json()
        headers = {"Authorization": f"Bearer {body['access_token']}"}
        return headers, body["user"]

    return _make


@pytest.fixture
def tool_factory() -> Callable[..., Awaitable[Any]]:
    """Insert a tool-metadata row directly (committed) for agent tests."""

    async def _make(
        *,
        name: str = "calculator",
        description: str = "A test tool.",
        input_schema: dict[str, Any] | None = None,
        is_enabled: bool = True,
    ) -> Any:
        from app.api.deps import async_session_factory
        from app.models.tool import ToolMetadata

        async with async_session_factory() as session:
            tool = ToolMetadata(
                name=name,
                description=description,
                input_schema=input_schema
                or {"type": "object", "properties": {"x": {"type": "number"}}},
                is_enabled=is_enabled,
            )
            session.add(tool)
            await session.commit()
            await session.refresh(tool)
            return tool

    return _make
