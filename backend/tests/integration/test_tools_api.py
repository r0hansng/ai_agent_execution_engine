"""Integration tests for the tool catalog API and registry->DB sync."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from httpx import AsyncClient

from app.api.deps import async_session_factory
from app.services.tool_service import ToolService

TOOLS_PATH = "/api/v1/tools"
AGENTS_PATH = "/api/v1/agents"

UserFactory = Callable[..., Any]


async def test_list_tools_requires_auth(client: AsyncClient) -> None:
    assert (await client.get(TOOLS_PATH)).status_code == 401


async def test_list_tools_returns_builtin_schemas(
    client: AsyncClient, make_user: UserFactory
) -> None:
    headers, _ = await make_user(client)
    response = await client.get(TOOLS_PATH, headers=headers)

    assert response.status_code == 200, response.text
    tools = response.json()
    names = {tool["name"] for tool in tools}
    assert names == {"calculator", "date_time", "text_file_reader"}

    calculator = next(tool for tool in tools if tool["name"] == "calculator")
    assert calculator["retry_safe"] is True
    assert calculator["timeout_seconds"] >= 1
    schema = calculator["input_schema"]
    assert schema["type"] == "object"
    assert "operation" in schema["properties"]


async def test_get_single_tool_and_404(client: AsyncClient, make_user: UserFactory) -> None:
    headers, _ = await make_user(client)

    ok = await client.get(f"{TOOLS_PATH}/date_time", headers=headers)
    assert ok.status_code == 200
    assert ok.json()["name"] == "date_time"
    assert "timezone" in ok.json()["input_schema"]["properties"]

    missing = await client.get(f"{TOOLS_PATH}/does_not_exist", headers=headers)
    assert missing.status_code == 404
    assert missing.json()["code"] == "RESOURCE_NOT_FOUND"


async def test_synced_tools_can_be_enabled_on_agent(
    client: AsyncClient, make_user: UserFactory
) -> None:
    # The ASGI test client does not run lifespan, so perform the same startup
    # sync explicitly (this is exactly what main.lifespan does).
    async with async_session_factory() as session:
        count = await ToolService(session).sync_registry_to_db()
    assert count == 3

    headers, _ = await make_user(client)
    response = await client.post(
        AGENTS_PATH,
        json={
            "name": "Research Assistant",
            "system_prompt": "Use tools carefully.",
            "model": "gpt-4o-mini",
            "enabled_tools": ["calculator", "date_time", "text_file_reader"],
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    assert response.json()["enabled_tools"] == [
        "calculator",
        "date_time",
        "text_file_reader",
    ]
