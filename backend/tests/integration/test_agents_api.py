"""Integration tests for agent CRUD, validation, and tool enablement."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import Any

import pytest
from httpx import AsyncClient

AGENTS_PATH = "/api/v1/agents"

Headers = dict[str, str]
UserFactory = Callable[..., Any]
ToolFactory = Callable[..., Any]


def _agent_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "name": "Research Assistant",
        "description": "Helps with research.",
        "system_prompt": "You are a careful research assistant.",
        "model": "gpt-4o-mini",
        "max_iterations": 6,
        "timeout_seconds": 60,
        "enabled_tools": [],
    }
    payload.update(overrides)
    return payload


async def _create_agent(client: AsyncClient, headers: Headers, **overrides: Any) -> dict[str, Any]:
    response = await client.post(AGENTS_PATH, json=_agent_payload(**overrides), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


async def test_create_agent_applies_defaults(client: AsyncClient, make_user: UserFactory) -> None:
    headers, _ = await make_user(client)

    response = await client.post(
        AGENTS_PATH,
        json={
            "name": "  My Agent  ",
            "system_prompt": "Be helpful.",
            "model": "gpt-4o-mini",
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    body = response.json()

    assert body["name"] == "My Agent"  # stripped
    assert body["description"] == ""
    assert body["max_iterations"] == 6
    assert body["timeout_seconds"] == 60
    assert body["token_budget"] is None
    assert body["is_enabled"] is True
    assert body["enabled_tools"] == []
    assert uuid.UUID(body["id"])
    assert body["created_at"] and body["updated_at"]


async def test_create_agent_with_tools_returns_sorted_names(
    client: AsyncClient, make_user: UserFactory, tool_factory: ToolFactory
) -> None:
    headers, _ = await make_user(client)
    await tool_factory(name="calculator")
    await tool_factory(name="date_time")

    body = await _create_agent(
        client, headers, enabled_tools=["date_time", "calculator", "calculator"]
    )
    # Duplicates removed and names sorted for a stable contract.
    assert body["enabled_tools"] == ["calculator", "date_time"]


async def test_create_agent_rejects_unknown_tool(
    client: AsyncClient, make_user: UserFactory
) -> None:
    headers, _ = await make_user(client)
    response = await client.post(
        AGENTS_PATH,
        json=_agent_payload(enabled_tools=["nonexistent_tool"]),
        headers=headers,
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert "nonexistent_tool" in response.json()["message"]


async def test_create_agent_rejects_disabled_tool(
    client: AsyncClient, make_user: UserFactory, tool_factory: ToolFactory
) -> None:
    headers, _ = await make_user(client)
    await tool_factory(name="turned_off", is_enabled=False)

    response = await client.post(
        AGENTS_PATH,
        json=_agent_payload(enabled_tools=["turned_off"]),
        headers=headers,
    )
    assert response.status_code == 422
    assert "turned_off" in response.json()["message"]


async def test_create_agent_rejects_disallowed_model(
    client: AsyncClient, make_user: UserFactory
) -> None:
    headers, _ = await make_user(client)
    response = await client.post(
        AGENTS_PATH, json=_agent_payload(model="gpt-999-turbo"), headers=headers
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    "field,value",
    [
        ("max_iterations", 0),
        ("max_iterations", 16),
        ("timeout_seconds", 4),
        ("timeout_seconds", 121),
        ("token_budget", 99),
        ("token_budget", 50_001),
        ("name", "   "),
        ("system_prompt", ""),
    ],
)
async def test_create_agent_enforces_bounds(
    client: AsyncClient, make_user: UserFactory, field: str, value: Any
) -> None:
    headers, _ = await make_user(client)
    response = await client.post(
        AGENTS_PATH, json=_agent_payload(**{field: value}), headers=headers
    )
    assert response.status_code == 422, (field, value, response.text)
    assert response.json()["code"] == "VALIDATION_ERROR"


async def test_create_agent_rejects_unknown_fields(
    client: AsyncClient, make_user: UserFactory
) -> None:
    headers, _ = await make_user(client)
    response = await client.post(
        AGENTS_PATH,
        json=_agent_payload(unexpected="nope"),
        headers=headers,
    )
    assert response.status_code == 422


async def test_list_agents_pagination_and_order(
    client: AsyncClient, make_user: UserFactory
) -> None:
    headers, _ = await make_user(client)
    for index in range(3):
        await _create_agent(client, headers, name=f"Agent {index}")

    first_page = await client.get(AGENTS_PATH, params={"page": 1, "page_size": 2}, headers=headers)
    assert first_page.status_code == 200
    data = first_page.json()
    assert len(data["items"]) == 2
    assert data["meta"]["total"] == 3
    assert data["meta"]["page"] == 1
    assert data["meta"]["page_size"] == 2
    assert data["meta"]["total_pages"] == 2
    # Newest first.
    assert data["items"][0]["name"] == "Agent 2"

    second_page = await client.get(AGENTS_PATH, params={"page": 2, "page_size": 2}, headers=headers)
    assert len(second_page.json()["items"]) == 1

    all_items = await client.get(AGENTS_PATH, headers=headers)
    assert len(all_items.json()["items"]) == 3


async def test_get_agent_by_id(client: AsyncClient, make_user: UserFactory) -> None:
    headers, _ = await make_user(client)
    created = await _create_agent(client, headers, name="Lookup Me")

    response = await client.get(f"{AGENTS_PATH}/{created['id']}", headers=headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Lookup Me"
    assert response.json()["id"] == created["id"]


async def test_get_missing_agent_returns_404(client: AsyncClient, make_user: UserFactory) -> None:
    headers, _ = await make_user(client)
    response = await client.get(f"{AGENTS_PATH}/{uuid.uuid4()}", headers=headers)
    assert response.status_code == 404
    assert response.json()["code"] == "RESOURCE_NOT_FOUND"


async def test_patch_updates_fields_and_tools(
    client: AsyncClient, make_user: UserFactory, tool_factory: ToolFactory
) -> None:
    headers, _ = await make_user(client)
    await tool_factory(name="calculator")
    created = await _create_agent(client, headers)

    response = await client.patch(
        f"{AGENTS_PATH}/{created['id']}",
        json={
            "name": "Updated Name",
            "max_iterations": 10,
            "enabled_tools": ["calculator"],
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["name"] == "Updated Name"
    assert body["max_iterations"] == 10
    assert body["enabled_tools"] == ["calculator"]
    # Unspecified fields are preserved.
    assert body["timeout_seconds"] == 60
    assert body["system_prompt"] == "You are a careful research assistant."

    persisted = await client.get(f"{AGENTS_PATH}/{created['id']}", headers=headers)
    assert persisted.json()["name"] == "Updated Name"
    assert persisted.json()["enabled_tools"] == ["calculator"]


async def test_patch_can_clear_token_budget(client: AsyncClient, make_user: UserFactory) -> None:
    headers, _ = await make_user(client)
    created = await _create_agent(client, headers, token_budget=1000)
    assert created["token_budget"] == 1000

    response = await client.patch(
        f"{AGENTS_PATH}/{created['id']}",
        json={"token_budget": None},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["token_budget"] is None


async def test_patch_invalid_model_and_unknown_field_rejected(
    client: AsyncClient, make_user: UserFactory
) -> None:
    headers, _ = await make_user(client)
    created = await _create_agent(client, headers)

    bad_model = await client.patch(
        f"{AGENTS_PATH}/{created['id']}",
        json={"model": "not-allowed-model"},
        headers=headers,
    )
    assert bad_model.status_code == 422

    extra = await client.patch(
        f"{AGENTS_PATH}/{created['id']}",
        json={"id": str(uuid.uuid4())},
        headers=headers,
    )
    assert extra.status_code == 422


async def test_delete_agent_then_404(client: AsyncClient, make_user: UserFactory) -> None:
    headers, _ = await make_user(client)
    created = await _create_agent(client, headers)

    deleted = await client.delete(f"{AGENTS_PATH}/{created['id']}", headers=headers)
    assert deleted.status_code == 204
    assert deleted.content == b""

    get_after = await client.get(f"{AGENTS_PATH}/{created['id']}", headers=headers)
    assert get_after.status_code == 404

    listing = await client.get(AGENTS_PATH, headers=headers)
    assert listing.json()["meta"]["total"] == 0


async def test_agents_require_authentication(client: AsyncClient) -> None:
    assert (await client.get(AGENTS_PATH)).status_code == 401
    assert (await client.post(AGENTS_PATH, json=_agent_payload())).status_code == 401
