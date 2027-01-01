"""Pure orchestrator tests using FakeLLMProvider and the real calculator tool.

No database and no network: the trace sink is in-memory.
"""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path

import pytest

from app.core.exceptions import (
    ExecutionTimeoutError,
    MaxIterationsExceededError,
    ToolNotAllowedError,
    UnknownToolError,
)
from app.engine.orchestrator import Orchestrator
from app.engine.state import AgentRunConfig, InMemoryTraceSink
from app.llm.errors import ProviderConfigError, ProviderRateLimitError
from app.llm.fake_provider import (
    FakeLLMProvider,
    final_response,
    multi_tool_response,
    tool_call_response,
)
from app.tools.base import ToolContext
from app.tools.implementations.calculator import CalculatorTool
from app.tools.registry import ToolRegistry


def _config(**overrides) -> AgentRunConfig:
    values = {
        "agent_id": uuid.uuid4(),
        "name": "Test Agent",
        "system_prompt": "You are a test agent.",
        "model": "gpt-4o-mini",
        "max_iterations": 6,
        "timeout_seconds": 30,
        "token_budget": None,
        "enabled_tools": ["calculator"],
    }
    values.update(overrides)
    return AgentRunConfig(**values)


def _registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    return registry


def _context(tmp_path: Path) -> ToolContext:
    return ToolContext(user_id=uuid.uuid4(), execution_id=uuid.uuid4(), upload_dir=tmp_path)


async def _run(responses, tmp_path, *, config=None, registry=None, **orch_kwargs):
    sink = InMemoryTraceSink()
    provider = FakeLLMProvider(responses)
    orchestrator = Orchestrator(
        llm=provider,
        registry=registry or _registry(),
        config=config or _config(),
        tool_context=_context(tmp_path),
        sink=sink,
        retry_base_delay=0,
        **orch_kwargs,
    )
    outcome = await orchestrator.run("do the math")
    return outcome, provider, sink, orchestrator


async def test_final_answer_without_tools(tmp_path) -> None:
    outcome, provider, sink, _ = await _run([final_response("The answer is 42.")], tmp_path)

    assert outcome.status.value == "completed"
    assert outcome.final_output == "The answer is 42."
    assert outcome.llm_call_count == 1
    assert outcome.tool_call_count == 0
    assert provider.call_count == 1

    roles = [m.role for m in sink.messages]
    assert roles == ["system", "user", "assistant"]
    step_types = [s.step_type for s in sink.steps]
    assert "llm_call" in step_types
    assert "final_response" in step_types


async def test_single_tool_call_then_final(tmp_path) -> None:
    responses = [
        tool_call_response("calculator", {"operation": "add", "a": 2, "b": 3}),
        final_response("2 + 3 = 5."),
    ]
    outcome, _provider, sink, _ = await _run(responses, tmp_path)

    assert outcome.final_output == "2 + 3 = 5."
    assert outcome.tool_call_count == 1
    assert outcome.llm_call_count == 2

    tool_steps = [s for s in sink.steps if s.step_type == "tool_call"]
    assert len(tool_steps) == 1
    assert tool_steps[0].tool_name == "calculator"
    assert tool_steps[0].output_preview["preview"]  # bounded JSON preview

    tool_messages = [m for m in sink.messages if m.role == "tool"]
    assert len(tool_messages) == 1
    assert tool_messages[0].tool_call_id == "call_1"
    assert '"result": 5' in tool_messages[0].content


async def test_multiple_tool_calls_in_one_turn_run_sequentially(tmp_path) -> None:
    responses = [
        multi_tool_response(
            [
                ("calculator", {"operation": "add", "a": 1, "b": 1}),
                ("calculator", {"operation": "multiply", "a": 6, "b": 7}),
            ]
        ),
        final_response("done"),
    ]
    outcome, _, sink, _ = await _run(responses, tmp_path)

    assert outcome.tool_call_count == 2
    tool_steps = [s for s in sink.steps if s.step_type == "tool_call"]
    assert len(tool_steps) == 2
    assert [s.tool_name for s in tool_steps] == ["calculator", "calculator"]
    assert len([m for m in sink.messages if m.role == "tool"]) == 2


async def test_max_iterations_exceeded(tmp_path) -> None:
    config = _config(max_iterations=3)
    provider = FakeLLMProvider(
        default=tool_call_response("calculator", {"operation": "sqrt", "a": 9})
    )
    sink = InMemoryTraceSink()
    orchestrator = Orchestrator(
        llm=provider,
        registry=_registry(),
        config=config,
        tool_context=_context(tmp_path),
        sink=sink,
        retry_base_delay=0,
    )

    with pytest.raises(MaxIterationsExceededError):
        await orchestrator.run("keep calling tools")

    assert provider.call_count == 3


async def test_execution_timeout_cancels_slow_provider(tmp_path) -> None:
    async def slow(**_kwargs):
        await asyncio.sleep(5)
        return final_response("too late")

    config = _config(timeout_seconds=1)
    provider = FakeLLMProvider([slow])
    sink = InMemoryTraceSink()
    orchestrator = Orchestrator(
        llm=provider,
        registry=_registry(),
        config=config,
        tool_context=_context(tmp_path),
        sink=sink,
        retry_base_delay=0,
    )

    with pytest.raises(ExecutionTimeoutError):
        await asyncio.wait_for(orchestrator.run("slow"), timeout=3)


async def test_non_retryable_provider_error_fails_fast(tmp_path) -> None:
    provider = FakeLLMProvider([ProviderConfigError("bad key")])
    sink = InMemoryTraceSink()
    orchestrator = Orchestrator(
        llm=provider,
        registry=_registry(),
        config=_config(),
        tool_context=_context(tmp_path),
        sink=sink,
        retry_base_delay=0,
    )

    with pytest.raises(ProviderConfigError):
        await orchestrator.run("hi")
    assert provider.call_count == 1  # no retries for config errors


async def test_retryable_provider_error_is_retried_then_raised(tmp_path) -> None:
    provider = FakeLLMProvider(default=ProviderRateLimitError("rate limited"))
    sink = InMemoryTraceSink()
    orchestrator = Orchestrator(
        llm=provider,
        registry=_registry(),
        config=_config(),
        tool_context=_context(tmp_path),
        sink=sink,
        max_llm_retries=1,
        retry_base_delay=0,
    )

    with pytest.raises(ProviderRateLimitError):
        await orchestrator.run("hi")

    assert provider.call_count == 2  # initial + one retry
    assert any(s.step_type == "retry" for s in sink.steps)


async def test_unknown_tool_terminates_with_guardrail_block(tmp_path) -> None:
    responses = [tool_call_response("ghost_tool", {})]
    sink = InMemoryTraceSink()
    orchestrator = Orchestrator(
        llm=FakeLLMProvider(responses),
        registry=_registry(),
        config=_config(),
        tool_context=_context(tmp_path),
        sink=sink,
    )

    with pytest.raises(UnknownToolError):
        await orchestrator.run("call ghost")

    blocks = [s for s in sink.steps if s.step_type == "guardrail_block"]
    assert len(blocks) == 1
    assert blocks[0].error_code == "UNKNOWN_TOOL"


async def test_disallowed_tool_terminates(tmp_path) -> None:
    responses = [tool_call_response("calculator", {"operation": "sqrt", "a": 4})]
    config = _config(enabled_tools=[])
    sink = InMemoryTraceSink()
    orchestrator = Orchestrator(
        llm=FakeLLMProvider(responses),
        registry=_registry(),
        config=config,
        tool_context=_context(tmp_path),
        sink=sink,
    )

    with pytest.raises(ToolNotAllowedError):
        await orchestrator.run("calc")

    block = next(s for s in sink.steps if s.step_type == "guardrail_block")
    assert block.error_code == "TOOL_NOT_ALLOWED"


async def test_invalid_arguments_feed_error_back_and_recover(tmp_path) -> None:
    responses = [
        tool_call_response("calculator", {"operation": "frobnicate", "a": 1}),
        final_response("I corrected the call."),
    ]
    outcome, _, sink, _ = await _run(responses, tmp_path)

    assert outcome.final_output == "I corrected the call."
    block = next(s for s in sink.steps if s.step_type == "guardrail_block")
    assert block.error_code == "INVALID_TOOL_ARGUMENTS"
    tool_messages = [m for m in sink.messages if m.role == "tool"]
    assert tool_messages and "Invalid tool arguments" in tool_messages[0].content
