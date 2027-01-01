"""Cross-user isolation: user B must see 404 (never 403) for A's resources.

Covers agents (Phase 02) and executions (Phase 05).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from httpx import AsyncClient

from app.api.deps import async_session_factory, get_llm_provider
from app.llm.fake_provider import FakeLLMProvider, final_response
from app.main import app
from app.services.tool_service import ToolService

AGENTS_PATH = "/api/v1/agents"
EXECUTIONS_PATH = "/api/v1/executions"

UserFactory = Callable[..., Any]


async def _create_agent(client: AsyncClient, headers: dict[str, str]) -> str:
    response = await client.post(
        AGENTS_PATH,
        json={
            "name": "Alice Private Agent",
            "system_prompt": "Secret instructions.",
            "model": "gpt-4o-mini",
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def test_agent_cross_user_access_returns_404(
    client: AsyncClient, make_user: UserFactory
) -> None:
    alice_headers, _ = await make_user(client, email="alice-owner@example.com")
    bob_headers, _ = await make_user(client, email="bob-other@example.com")

    agent_id = await _create_agent(client, alice_headers)
    url = f"{AGENTS_PATH}/{agent_id}"

    assert (await client.get(url, headers=bob_headers)).status_code == 404
    patch_bob = await client.patch(url, json={"name": "Hijacked"}, headers=bob_headers)
    assert patch_bob.status_code == 404
    delete_bob = await client.delete(url, headers=bob_headers)
    assert delete_bob.status_code == 404

    list_bob = await client.get(AGENTS_PATH, headers=bob_headers)
    assert list_bob.json()["items"] == []

    # Owner still sees and can access the agent.
    assert (await client.get(url, headers=alice_headers)).status_code == 200


async def test_execution_cross_user_access_returns_404(
    client: AsyncClient, make_user: UserFactory
) -> None:
    # Tools must exist for agent creation + execution.
    async with async_session_factory() as session:
        await ToolService(session).sync_registry_to_db()

    alice_headers, _ = await make_user(client, email="alice-runs@example.com")
    bob_headers, _ = await make_user(client, email="bob-observer@example.com")

    agent_id = await _create_agent(client, alice_headers)

    fake = FakeLLMProvider([final_response("Alice-only result.")])
    app.dependency_overrides[get_llm_provider] = lambda: fake
    try:
        created = await client.post(
            EXECUTIONS_PATH,
            json={"agent_id": agent_id, "task": "private task"},
            headers=alice_headers,
        )
        assert created.status_code == 200, created.text
        execution_id = created.json()["id"]
    finally:
        app.dependency_overrides.clear()

    url = f"{EXECUTIONS_PATH}/{execution_id}"

    # Bob cannot read the execution, its steps, or delete it.
    get_bob = await client.get(url, headers=bob_headers)
    assert get_bob.status_code == 404
    assert get_bob.json()["code"] == "RESOURCE_NOT_FOUND"

    steps_bob = await client.get(f"{url}/steps", headers=bob_headers)
    assert steps_bob.status_code == 404

    delete_bob = await client.delete(url, headers=bob_headers)
    assert delete_bob.status_code == 404

    # Bob's execution list does not leak Alice's run.
    list_bob = await client.get(EXECUTIONS_PATH, headers=bob_headers)
    assert list_bob.json()["items"] == []
    assert list_bob.json()["meta"]["total"] == 0

    # Alice can still read it.
    assert (await client.get(url, headers=alice_headers)).status_code == 200
