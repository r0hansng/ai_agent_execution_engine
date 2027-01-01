"""Integration tests for GET /api/v1/dashboard/summary."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from httpx import AsyncClient

from app.api.deps import get_llm_provider
from app.llm.errors import ProviderConfigError
from app.llm.fake_provider import FakeLLMProvider, final_response
from app.main import app

DASHBOARD_PATH = "/api/v1/dashboard/summary"
AGENTS_PATH = "/api/v1/agents"
EXEC_PATH = "/api/v1/executions"

UserFactory = Callable[..., Any]


@pytest.fixture(autouse=True)
def _clear_overrides():
    yield
    app.dependency_overrides.clear()


async def test_dashboard_requires_auth(client: AsyncClient) -> None:
    assert (await client.get(DASHBOARD_PATH)).status_code == 401


async def test_empty_dashboard_is_all_zero(client: AsyncClient, make_user: UserFactory) -> None:
    headers, _ = await make_user(client)
    response = await client.get(DASHBOARD_PATH, headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total_executions"] == 0
    assert body["completed_executions"] == 0
    assert body["failed_executions"] == 0
    assert body["timed_out_executions"] == 0
    assert body["agent_count"] == 0
    assert body["recent_executions"] == []


async def test_dashboard_aggregates_real_runs(client: AsyncClient, make_user: UserFactory) -> None:
    headers, _ = await make_user(client)

    agent = await client.post(
        AGENTS_PATH,
        json={
            "name": "Dashboard Agent",
            "system_prompt": "Be brief.",
            "model": "gpt-4o-mini",
        },
        headers=headers,
    )
    agent_id = agent.json()["id"]

    fake = FakeLLMProvider([final_response("all good"), ProviderConfigError("bad key")])
    app.dependency_overrides[get_llm_provider] = lambda: fake

    ok_run = await client.post(
        EXEC_PATH,
        json={"agent_id": agent_id, "task": "succeed"},
        headers=headers,
    )
    assert ok_run.status_code == 200
    assert ok_run.json()["status"] == "completed"

    failed_run = await client.post(
        EXEC_PATH,
        json={"agent_id": agent_id, "task": "fail please"},
        headers=headers,
    )
    assert failed_run.status_code == 200
    assert failed_run.json()["status"] == "failed"
    assert failed_run.json()["error_code"] == "PROVIDER_CONFIG"

    response = await client.get(DASHBOARD_PATH, headers=headers)
    assert response.status_code == 200
    summary = response.json()

    assert summary["agent_count"] == 1
    assert summary["total_executions"] == 2
    assert summary["completed_executions"] == 1
    assert summary["failed_executions"] == 1
    assert summary["timed_out_executions"] == 0
    assert len(summary["recent_executions"]) == 2
    # Newest first: the failed run was created last.
    assert summary["recent_executions"][0]["status"] == "failed"
    assert summary["recent_executions"][1]["status"] == "completed"
