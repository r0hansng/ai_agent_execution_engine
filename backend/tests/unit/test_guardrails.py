"""Unit tests for retry, redaction, limits, tool policy, and tool timeout."""

from __future__ import annotations

import asyncio
import time
import uuid
from pathlib import Path

import pytest
from pydantic import BaseModel

from app.core.exceptions import (
    ExecutionTimeoutError,
    ToolArgumentValidationError,
    ToolNotAllowedError,
    UnknownToolError,
)
from app.engine.orchestrator import Orchestrator
from app.engine.state import AgentRunConfig, InMemoryTraceSink
from app.guardrails.limits import (
    ensure_time_remaining,
    token_budget_exceeded,
)
from app.guardrails.output_sanitizer import (
    bound_tool_content,
    make_preview,
    redact_secrets,
)
from app.guardrails.retry import retry_async
from app.guardrails.tool_policy import validate_tool_call
from app.llm.errors import ProviderRateLimitError
from app.llm.fake_provider import FakeLLMProvider, final_response, tool_call_response
from app.tools.base import BaseTool, ToolContext
from app.tools.implementations.calculator import CalculatorTool
from app.tools.registry import ToolRegistry


# --------------------------------------------------------------------------- #
# Retry
# --------------------------------------------------------------------------- #
async def test_retry_succeeds_after_transient_failures() -> None:
    calls = 0

    async def operation() -> str:
        nonlocal calls
        calls += 1
        if calls < 3:
            raise ProviderRateLimitError("rate")
        return "ok"

    result = await retry_async(operation, max_retries=3, base_delay=0.001, jitter=False)
    assert result == "ok"
    assert calls == 3


async def test_retry_exhausts_and_reraises() -> None:
    calls = 0

    async def operation() -> None:
        nonlocal calls
        calls += 1
        raise ProviderRateLimitError("rate")

    with pytest.raises(ProviderRateLimitError):
        await retry_async(operation, max_retries=1, base_delay=0.001, jitter=False)
    assert calls == 2


async def test_non_retryable_fails_immediately() -> None:
    calls = 0

    async def operation() -> None:
        nonlocal calls
        calls += 1
        raise ValueError("permanent")

    with pytest.raises(ValueError):
        await retry_async(operation, max_retries=3, base_delay=0.001)
    assert calls == 1


async def test_retry_deadline_stops_backoff() -> None:
    calls = 0

    async def operation() -> None:
        nonlocal calls
        calls += 1
        raise ProviderRateLimitError("rate")

    with pytest.raises(ProviderRateLimitError):
        await retry_async(
            operation,
            max_retries=5,
            base_delay=1.0,
            deadline=time.monotonic() - 1,  # already expired
        )
    assert calls == 1


async def test_on_retry_callback_invoked() -> None:
    retries: list[int] = []

    async def operation() -> None:
        raise ProviderRateLimitError("rate")

    async def on_retry(_exc, attempt: int, _delay: float) -> None:
        retries.append(attempt)

    with pytest.raises(ProviderRateLimitError):
        await retry_async(
            operation,
            max_retries=2,
            base_delay=0.001,
            jitter=False,
            on_retry=on_retry,
        )
    assert retries == [1, 2]


# --------------------------------------------------------------------------- #
# Sanitization
# --------------------------------------------------------------------------- #
def test_redact_common_secret_formats() -> None:
    assert "sk-***REDACTED***" in redact_secrets("key is sk-ABCDEF1234567890")
    redacted_bearer = redact_secrets("Authorization: Bearer abcdef1234567890")
    assert "abcdef1234567890" not in redacted_bearer
    assert "***REDACTED***" in redacted_bearer
    redacted_kv = redact_secrets('api_key="supersecretvalue123"')
    assert "supersecretvalue123" not in redacted_kv


def test_make_preview_truncates() -> None:
    preview = make_preview({"blob": "x" * 5000}, max_chars=100)
    assert preview["truncated"] is True
    assert len(preview["preview"]) <= 100


def test_bound_tool_content_appends_marker() -> None:
    bounded = bound_tool_content("y" * 500, max_chars=50)
    assert len(bounded) < 500
    assert "truncated" in bounded


# --------------------------------------------------------------------------- #
# Limits
# --------------------------------------------------------------------------- #
def test_token_budget_requires_measured_usage() -> None:
    # D-09: missing usage must not trip the budget.
    assert token_budget_exceeded(100, None, None) is False
    assert token_budget_exceeded(100, 60, 60) is True
    assert token_budget_exceeded(100, 10, 10) is False
    assert token_budget_exceeded(None, 10_000, 10_000) is False


def test_ensure_time_remaining_raises_on_past_deadline() -> None:
    with pytest.raises(ExecutionTimeoutError):
        ensure_time_remaining(time.monotonic() - 1)


# --------------------------------------------------------------------------- #
# Tool policy
# --------------------------------------------------------------------------- #
def test_validate_tool_call_success() -> None:
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    tool, args = validate_tool_call(
        registry=registry,
        enabled_tool_names=["calculator"],
        tool_name="calculator",
        raw_arguments={"operation": "add", "a": 1, "b": 2},
    )
    assert tool.name == "calculator"
    assert args.a == 1


def test_validate_unknown_and_disallowed() -> None:
    registry = ToolRegistry()
    registry.register(CalculatorTool())

    with pytest.raises(UnknownToolError):
        validate_tool_call(
            registry=registry,
            enabled_tool_names=["calculator"],
            tool_name="ghost",
            raw_arguments={},
        )

    with pytest.raises(ToolNotAllowedError):
        validate_tool_call(
            registry=registry,
            enabled_tool_names=[],
            tool_name="calculator",
            raw_arguments={"operation": "sqrt", "a": 4},
        )


def test_validate_bad_arguments_hides_values() -> None:
    registry = ToolRegistry()
    registry.register(CalculatorTool())

    with pytest.raises(ToolArgumentValidationError) as exc_info:
        validate_tool_call(
            registry=registry,
            enabled_tool_names=["calculator"],
            tool_name="calculator",
            raw_arguments={
                "operation": "add",
                "a": 1,
                "b": 2,
                "token": "sk-supersecretvalue9999",
            },
        )
    message = exc_info.value.message
    assert "sk-supersecretvalue9999" not in message
    assert "Invalid tool arguments" in message


# --------------------------------------------------------------------------- #
# Tool timeout through the orchestrator (slow tool gets cancelled)
# --------------------------------------------------------------------------- #
class _SlowArgs(BaseModel):
    pass


class SlowTool(BaseTool):
    name = "slow_tool"
    description = "Sleeps for a while."
    args_schema = _SlowArgs
    timeout_seconds = 1
    retry_safe = False

    async def execute(self, arguments, context: ToolContext) -> dict:
        await asyncio.sleep(5)
        return {"ok": True}


async def test_slow_tool_timeout_records_error_and_run_recovers(tmp_path: Path) -> None:
    registry = ToolRegistry()
    registry.register(SlowTool())

    config = AgentRunConfig(
        agent_id=uuid.uuid4(),
        name="slow",
        system_prompt="sys",
        model="m",
        max_iterations=4,
        timeout_seconds=30,  # overall deadline generous; per-tool timeout bites
        token_budget=None,
        enabled_tools=["slow_tool"],
    )
    context = ToolContext(user_id=uuid.uuid4(), execution_id=uuid.uuid4(), upload_dir=tmp_path)
    sink = InMemoryTraceSink()
    provider = FakeLLMProvider(
        [
            tool_call_response("slow_tool", {}, call_id="slow-1"),
            final_response("recovered after tool timeout"),
        ]
    )
    orchestrator = Orchestrator(
        llm=provider,
        registry=registry,
        config=config,
        tool_context=context,
        sink=sink,
        retry_base_delay=0,
    )

    # Force a very small per-tool timeout regardless of the tool default.
    orchestrator.registry.get("slow_tool").timeout_seconds = 0.05

    outcome = await asyncio.wait_for(orchestrator.run("go"), timeout=5)
    assert outcome.final_output == "recovered after tool timeout"

    error_steps = [s for s in sink.steps if s.step_type == "tool_error"]
    assert len(error_steps) == 1
    assert error_steps[0].status == "timed_out"
    tool_messages = [m for m in sink.messages if m.role == "tool"]
    assert tool_messages and "timed out" in tool_messages[0].content
