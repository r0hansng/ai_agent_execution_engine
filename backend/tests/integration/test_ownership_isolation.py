"""Cross-user isolation: user B must see 404 (never 403) for A's resources.

Phase 02 covers agents; Phase 05 extends this file to executions.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from httpx import AsyncClient

AGENTS_PATH = "/api/v1/agents"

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

    # Bob cannot read Alice's agent.
    get_bob = await client.get(url, headers=bob_headers)
    assert get_bob.status_code == 404
    assert get_bob.json()["code"] == "RESOURCE_NOT_FOUND"

    # Bob cannot update it.
    patch_bob = await client.patch(url, json={"name": "Hijacked"}, headers=bob_headers)
    assert patch_bob.status_code == 404

    # Bob cannot delete it.
    delete_bob = await client.delete(url, headers=bob_headers)
    assert delete_bob.status_code == 404

    # Bob's list is empty (Alice's agent is not leaked).
    list_bob = await client.get(AGENTS_PATH, headers=bob_headers)
    assert list_bob.status_code == 200
    assert list_bob.json()["items"] == []
    assert list_bob.json()["meta"]["total"] == 0

    # Alice's agent is untouched and still accessible.
    get_alice = await client.get(url, headers=alice_headers)
    assert get_alice.status_code == 200
    assert get_alice.json()["name"] == "Alice Private Agent"
