"""End-to-end execution API tests with FakeLLMProvider + real PostgreSQL."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.api.deps import async_session_factory, get_llm_provider
from app.llm.fake_provider import FakeLLMProvider, final_response, tool_call_response
from app.main import app
from app.models.execution import ExecutionStep
from app.models.message import ExecutionMessage
from app.services.tool_service import ToolService

AGENTS_PATH = "/api/v1/agents"
EXEC_PATH = "/api/v1/executions"

UserFactory = Callable[..., Any]


@pytest.fixture(autouse=True)
def _clear_provider_overrides():
    yield
    app.dependency_overrides.clear()


async def _prepare_agent(
    client: AsyncClient,
    make_user: UserFactory,
    *,
    enabled_tools: list[str] | None = None,
    is_enabled: bool = True,
) -> tuple[dict[str, str], str]:
    # The ASGI client does not run lifespan; perform the same tool sync.
    async with async_session_factory() as session:
        await ToolService(session).sync_registry_to_db()

    headers, _ = await make_user(client)
    response = await client.post(
        AGENTS_PATH,
        json={
            "name": "Research Assistant",
            "system_prompt": "Use tools, then answer.",
            "model": "gpt-4o-mini",
            "enabled_tools": enabled_tools or ["calculator"],
            "is_enabled": is_enabled,
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return headers, response.json()["id"]


def _scripted_provider(responses: list[Any]) -> FakeLLMProvider:
    fake = FakeLLMProvider(responses)
    app.dependency_overrides[get_llm_provider] = lambda: fake
    return fake


async def test_execution_runs_calculator_and_persists_trace(
    client: AsyncClient, make_user: UserFactory
) -> None:
    headers, agent_id = await _prepare_agent(client, make_user)
    _scripted_provider(
        [
            tool_call_response(
                "calculator",
                {"operation": "percentage_change", "a": 80, "b": 100},
            ),
            final_response("The percentage increase from 80 to 100 is 25%."),
        ]
    )

    response = await client.post(
        EXEC_PATH,
        json={
            "agent_id": agent_id,
            "task": "What is the percentage increase from 80 to 100?",
        },
        headers=headers,
    )

    assert response.status_code == 200, response.text
    body = response.json()
    execution_id = body["id"]

    assert body["status"] == "completed"
    assert "25%" in body["final_output"]
    assert body["agent_id"] == agent_id
    assert body["agent_name_snapshot"] == "Research Assistant"
    assert body["tool_call_count"] == 1
    assert body["llm_call_count"] == 2
    assert body["iteration_count"] == 2
    # Fake provider reports 10/6 for the tool turn and 12/8 for the final.
    assert body["input_tokens"] == 22
    assert body["output_tokens"] == 14
    assert body["usage"]["total_tokens"] == 36
    assert body["duration_ms"] is not None and body["duration_ms"] >= 0
    assert body["error_code"] is None

    # Detail endpoint.
    detail = await client.get(f"{EXEC_PATH}/{execution_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["id"] == execution_id

    # Ordered steps.
    steps_response = await client.get(f"{EXEC_PATH}/{execution_id}/steps", headers=headers)
    assert steps_response.status_code == 200
    steps = steps_response.json()
    assert [step["step_type"] for step in steps] == [
        "llm_call",
        "tool_call",
        "llm_call",
        "final_response",
    ]
    assert all("sequence_number" in step for step in steps)
    assert [step["sequence_number"] for step in steps] == [1, 2, 3, 4]

    # Messages persisted (system, user, assistant(tool_calls), tool, assistant).
    async with async_session_factory() as session:
        message_count = await session.scalar(
            select(func.count())
            .select_from(ExecutionMessage)
            .where(ExecutionMessage.execution_id == uuid.UUID(execution_id))
        )
        step_count = await session.scalar(
            select(func.count())
            .select_from(ExecutionStep)
            .where(ExecutionStep.execution_id == uuid.UUID(execution_id))
        )
    assert message_count == 5
    assert step_count == 4

    # List endpoint includes the run.
    listing = await client.get(EXEC_PATH, headers=headers)
    assert listing.status_code == 200
    assert listing.json()["meta"]["total"] == 1
    assert listing.json()["items"][0]["id"] == execution_id


async def test_execution_with_unknown_agent_is_404(
    client: AsyncClient, make_user: UserFactory
) -> None:
    headers, _ = await _prepare_agent(client, make_user)
    _scripted_provider([final_response("should not run")])

    response = await client.post(
        EXEC_PATH,
        json={"agent_id": str(uuid.uuid4()), "task": "hello"},
        headers=headers,
    )
    assert response.status_code == 404
    assert response.json()["code"] == "RESOURCE_NOT_FOUND"


async def test_execution_on_disabled_agent_is_409(
    client: AsyncClient, make_user: UserFactory
) -> None:
    headers, agent_id = await _prepare_agent(client, make_user, is_enabled=False)
    _scripted_provider([final_response("x")])

    response = await client.post(
        EXEC_PATH,
        json={"agent_id": agent_id, "task": "run"},
        headers=headers,
    )
    assert response.status_code == 409
    assert response.json()["code"] == "AGENT_DISABLED"


async def test_execution_validates_payload(client: AsyncClient, make_user: UserFactory) -> None:
    headers, agent_id = await _prepare_agent(client, make_user)

    blank_task = await client.post(
        EXEC_PATH,
        json={"agent_id": agent_id, "task": "   "},
        headers=headers,
    )
    assert blank_task.status_code == 422

    extra_field = await client.post(
        EXEC_PATH,
        json={"agent_id": agent_id, "task": "ok", "unexpected": 1},
        headers=headers,
    )
    assert extra_field.status_code == 422


async def test_get_missing_execution_and_steps_are_404(
    client: AsyncClient, make_user: UserFactory
) -> None:
    headers, _ = await make_user(client)
    missing = uuid.uuid4()
    assert (await client.get(f"{EXEC_PATH}/{missing}", headers=headers)).status_code == 404
    assert (await client.get(f"{EXEC_PATH}/{missing}/steps", headers=headers)).status_code == 404


async def test_delete_execution_cascades_steps_and_messages(
    client: AsyncClient, make_user: UserFactory
) -> None:
    headers, agent_id = await _prepare_agent(client, make_user)
    _scripted_provider(
        [
            tool_call_response("calculator", {"operation": "add", "a": 1, "b": 1}),
            final_response("2"),
        ]
    )

    created = await client.post(
        EXEC_PATH,
        json={"agent_id": agent_id, "task": "1+1"},
        headers=headers,
    )
    execution_id = created.json()["id"]

    deleted = await client.delete(f"{EXEC_PATH}/{execution_id}", headers=headers)
    assert deleted.status_code == 204

    assert (await client.get(f"{EXEC_PATH}/{execution_id}", headers=headers)).status_code == 404
    assert (
        await client.get(f"{EXEC_PATH}/{execution_id}/steps", headers=headers)
    ).status_code == 404

    async with async_session_factory() as session:
        steps = await session.scalar(
            select(func.count())
            .select_from(ExecutionStep)
            .where(ExecutionStep.execution_id == uuid.UUID(execution_id))
        )
        messages = await session.scalar(
            select(func.count())
            .select_from(ExecutionMessage)
            .where(ExecutionMessage.execution_id == uuid.UUID(execution_id))
        )
    assert steps == 0
    assert messages == 0


async def test_list_executions_filters_by_status(
    client: AsyncClient, make_user: UserFactory
) -> None:
    headers, agent_id = await _prepare_agent(client, make_user)
    _scripted_provider([final_response("done")])
    await client.post(
        EXEC_PATH,
        json={"agent_id": agent_id, "task": "hello"},
        headers=headers,
    )

    completed = await client.get(EXEC_PATH, params={"status": "completed"}, headers=headers)
    assert completed.status_code == 200
    assert completed.json()["meta"]["total"] == 1

    failed = await client.get(EXEC_PATH, params={"status": "failed"}, headers=headers)
    assert failed.json()["meta"]["total"] == 0

    by_agent = await client.get(EXEC_PATH, params={"agent_id": agent_id}, headers=headers)
    assert by_agent.json()["meta"]["total"] == 1
