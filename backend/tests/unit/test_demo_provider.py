"""Tests for the deterministic offline demo brain."""

from __future__ import annotations

from app.llm.fake_provider import build_demo_fake_provider
from app.llm.schemas import LLMMessage


async def test_demo_percentage_flow() -> None:
    provider = build_demo_fake_provider()

    first = await provider.generate(
        model="m",
        messages=[
            LLMMessage(
                role="user",
                content="What was the percentage increase from 80 to 100?",
            )
        ],
        tools=[],
        timeout_seconds=10,
    )
    assert first.is_final is False
    call = first.tool_calls[0]
    assert call.name == "calculator"
    assert call.arguments == {
        "operation": "percentage_change",
        "a": 80.0,
        "b": 100.0,
    }

    second = await provider.generate(
        model="m",
        messages=[
            LLMMessage(
                role="tool",
                tool_call_id=call.call_id,
                content='{"operation": "percentage_change", "result": 25}',
            )
        ],
        tools=[],
        timeout_seconds=10,
    )
    assert second.is_final is True
    assert "25" in (second.content or "")


async def test_demo_arithmetic_routing() -> None:
    provider = build_demo_fake_provider()
    response = await provider.generate(
        model="m",
        messages=[LLMMessage(role="user", content="Please compute 2 + 3")],
        tools=[],
        timeout_seconds=10,
    )
    assert response.tool_calls[0].name == "calculator"
    assert response.tool_calls[0].arguments["operation"] == "add"


async def test_demo_unknown_request_returns_final() -> None:
    provider = build_demo_fake_provider()
    response = await provider.generate(
        model="m",
        messages=[LLMMessage(role="user", content="tell me something")],
        tools=[],
        timeout_seconds=10,
    )
    assert response.is_final is True
    assert response.content
