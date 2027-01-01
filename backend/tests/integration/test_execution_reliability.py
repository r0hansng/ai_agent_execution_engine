"""Phase 06: idempotency replay and concurrent execution isolation."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.api.deps import async_session_factory, get_llm_provider
from app.llm.base import BaseLLMProvider
from app.llm.fake_provider import FakeLLMProvider, final_response, tool_call_response
from app.main import app
from app.models.execution import ExecutionStep
from app.models.message import ExecutionMessage
from app.services.tool_service import ToolService

AGENTS_PATH = "/api/v1/agents"
EXEC_PATH = "/api/v1/executions"

UserFactory = Callable[..., Any]


@pytest.fixture(autouse=True)
def _clear_overrides():
    yield
    app.dependency_overrides.clear()


async def _setup_agent(client: AsyncClient, make_user: UserFactory):
    async with async_session_factory() as session:
        await ToolService(session).sync_registry_to_db()
    headers, _ = await make_user(client)
    response = await client.post(
        AGENTS_PATH,
        json={
            "name": "Reliability Agent",
            "system_prompt": "Use tools then answer.",
            "model": "gpt-4o-mini",
            "enabled_tools": ["calculator"],
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return headers, response.json()["id"]


def _override_with(provider: BaseLLMProvider) -> BaseLLMProvider:
    app.dependency_overrides[get_llm_provider] = lambda: provider
    return provider


# --------------------------------------------------------------------------- #
# Idempotency (D-13)
# --------------------------------------------------------------------------- #
async def test_idempotency_key_replays_existing_execution(
    client: AsyncClient, make_user: UserFactory
) -> None:
    headers, agent_id = await _setup_agent(client, make_user)

    # Two full runs worth of scripts; the replay must NOT consume the second.
    fake = _override_with(
        FakeLLMProvider(
            [
                tool_call_response("calculator", {"operation": "add", "a": 1, "b": 1}),
                final_response("first run = 2"),
                tool_call_response("calculator", {"operation": "add", "a": 2, "b": 2}),
                final_response("second run = 4"),
            ]
        )
    )

    payload = {"agent_id": agent_id, "task": "idempotent task"}
    idempotent_headers = {**headers, "Idempotency-Key": "idem-key-001"}

    first = await client.post(EXEC_PATH, json=payload, headers=idempotent_headers)
    assert first.status_code == 200, first.text
    execution_id = first.json()["id"]
    assert fake.call_count == 2

    # Replay with the same key returns the same execution and does not re-run.
    replay = await client.post(EXEC_PATH, json=payload, headers=idempotent_headers)
    assert replay.status_code == 200
    assert replay.json()["id"] == execution_id
    assert fake.call_count == 2

    steps = await client.get(f"{EXEC_PATH}/{execution_id}/steps", headers=headers)
    assert len(steps.json()) == 4

    # A different key creates a separate execution and consumes the next script.
    second = await client.post(
        EXEC_PATH,
        json=payload,
        headers={**headers, "Idempotency-Key": "idem-key-002"},
    )
    assert second.status_code == 200
    assert second.json()["id"] != execution_id
    assert fake.call_count == 4


# --------------------------------------------------------------------------- #
# Concurrency isolation
# --------------------------------------------------------------------------- #
class _RoutingProvider(BaseLLMProvider):
    """Routes two distinct tasks to distinct calculator calls and echoes result."""

    def __init__(self) -> None:
        self.calls = 0

    async def generate(self, *, model, messages, tools, timeout_seconds):
        self.calls += 1
        last = messages[-1]
        if last.role == "user":
            text = last.content or ""
            if "100" in text:
                return tool_call_response(
                    "calculator",
                    {"operation": "add", "a": 100, "b": 200},
                    call_id="call-a",
                )
            return tool_call_response(
                "calculator",
                {"operation": "multiply", "a": 7, "b": 8},
                call_id="call-b",
            )
        # After the tool result, echo it in the final answer.
        return final_response(f"FINAL::{last.content}")


async def test_concurrent_executions_are_isolated(
    client: AsyncClient, make_user: UserFactory
) -> None:
    headers, agent_id = await _setup_agent(client, make_user)
    provider = _override_with(_RoutingProvider())

    task_a = "Please add 100 and 200 for me."
    task_b = "Please multiply 7 and 8 for me."

    response_a, response_b = await asyncio.gather(
        client.post(
            EXEC_PATH,
            json={"agent_id": agent_id, "task": task_a},
            headers=headers,
        ),
        client.post(
            EXEC_PATH,
            json={"agent_id": agent_id, "task": task_b},
            headers=headers,
        ),
    )

    assert response_a.status_code == 200, response_a.text
    assert response_b.status_code == 200, response_b.text

    body_a = response_a.json()
    body_b = response_b.json()
    id_a = body_a["id"]
    id_b = body_b["id"]
    assert id_a != id_b

    # Each run got its own answer.
    assert "300" in body_a["final_output"]
    assert "56" in body_b["final_output"]
    assert provider.calls == 4  # two LLM turns per execution

    async with async_session_factory() as session:
        for execution_id, expected, forbidden in [
            (id_a, "300", "56"),
            (id_b, "56", "300"),
        ]:
            eid = uuid.UUID(execution_id)
            messages = (
                (
                    await session.execute(
                        select(ExecutionMessage)
                        .where(ExecutionMessage.execution_id == eid)
                        .order_by(ExecutionMessage.sequence_number)
                    )
                )
                .scalars()
                .all()
            )
            steps = (
                (
                    await session.execute(
                        select(ExecutionStep)
                        .where(ExecutionStep.execution_id == eid)
                        .order_by(ExecutionStep.sequence_number)
                    )
                )
                .scalars()
                .all()
            )

            assert len(messages) == 5
            assert len(steps) == 4
            joined = " ".join(m.content or "" for m in messages)
            assert expected in joined
            assert forbidden not in joined

        # No message/step rows leaked across executions.
        total_messages = await session.scalar(select(func.count()).select_from(ExecutionMessage))
        total_steps = await session.scalar(select(func.count()).select_from(ExecutionStep))
    assert total_messages == 10
    assert total_steps == 8
