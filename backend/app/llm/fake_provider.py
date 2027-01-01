"""Deterministic, scripted provider for tests and offline demos.

Responses are consumed FIFO. Each script item may be:

* an :class:`~app.llm.schemas.LLMResponse` (returned as-is),
* an :class:`Exception` instance (raised),
* an async/sync callable receiving ``(model, messages, tools)`` and returning
  an :class:`LLMResponse` (or raising).

Every call is recorded in :attr:`FakeLLMProvider.calls` for assertions.
"""

from __future__ import annotations

import inspect
import json
import re
from collections.abc import Callable
from typing import Any

from .base import BaseLLMProvider
from .schemas import LLMMessage, LLMResponse, ToolCall

ScriptItem = LLMResponse | Exception | Callable[..., Any]


def final_response(
    text: str,
    *,
    input_tokens: int | None = 12,
    output_tokens: int | None = 8,
    provider_request_id: str | None = "fake-final",
) -> LLMResponse:
    """Build a final-answer response."""
    return LLMResponse(
        is_final=True,
        content=text,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        provider_request_id=provider_request_id,
    )


def tool_call_response(
    name: str,
    arguments: dict[str, Any],
    *,
    call_id: str = "call_1",
    content: str | None = None,
    input_tokens: int | None = 10,
    output_tokens: int | None = 6,
) -> LLMResponse:
    """Build a response requesting a single tool call."""
    return LLMResponse(
        is_final=False,
        content=content,
        tool_calls=[ToolCall(call_id=call_id, name=name, arguments=arguments)],
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        provider_request_id=f"fake-tool-{call_id}",
    )


def multi_tool_response(
    calls: list[tuple[str, dict[str, Any]] | ToolCall],
    *,
    input_tokens: int | None = 14,
    output_tokens: int | None = 9,
) -> LLMResponse:
    """Build a response requesting several tool calls in one turn."""
    tool_calls: list[ToolCall] = []
    for index, item in enumerate(calls, start=1):
        if isinstance(item, ToolCall):
            tool_calls.append(item)
        else:
            name, arguments = item
            tool_calls.append(ToolCall(call_id=f"call_{index}", name=name, arguments=arguments))
    return LLMResponse(
        is_final=False,
        tool_calls=tool_calls,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        provider_request_id="fake-multi-tool",
    )


class FakeLLMProvider(BaseLLMProvider):
    """Scripted provider used by unit/integration tests and the fake demo mode."""

    def __init__(
        self,
        responses: list[ScriptItem] | None = None,
        *,
        default: ScriptItem | None = None,
    ) -> None:
        self._script: list[ScriptItem] = list(responses or [])
        self._default = default
        #: Recorded calls as ``{"model", "messages", "tools", "timeout"}``.
        self.calls: list[dict[str, Any]] = []

    @property
    def call_count(self) -> int:
        return len(self.calls)

    def remaining(self) -> int:
        return len(self._script)

    def queue(self, item: ScriptItem) -> None:
        """Append one more scripted item (fluent test setup)."""
        self._script.append(item)

    async def generate(
        self,
        *,
        model: str,
        messages: list[LLMMessage],
        tools: list[dict[str, Any]],
        timeout_seconds: float,
    ) -> LLMResponse:
        # Record a shallow copy of messages so later mutation is observable
        # only through the stored model objects (tests assert on content).
        self.calls.append(
            {
                "model": model,
                "messages": list(messages),
                "tools": list(tools),
                "timeout_seconds": timeout_seconds,
            }
        )

        if self._script:
            item = self._script.pop(0)
        elif self._default is not None:
            item = self._default
        else:
            raise AssertionError(
                "FakeLLMProvider received an unexpected call: no scripted "
                "responses remain and no default was configured."
            )

        return await self._resolve(item, model, messages, tools)

    @staticmethod
    async def _resolve(
        item: ScriptItem,
        model: str,
        messages: list[LLMMessage],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        if isinstance(item, Exception):
            raise item
        if callable(item):
            result = item(model=model, messages=messages, tools=tools)
            if inspect.isawaitable(result):
                result = await result
            return result
        return item


# --------------------------------------------------------------------------- #
# Deterministic offline "demo brain"
# --------------------------------------------------------------------------- #
# A tiny rule-based responder that drives the real built-in tools so the full
# stack is demoable with no API key. It is still the FakeLLMProvider (no new
# provider/SDK); tests normally script responses explicitly instead.
_NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")
_FILENAME_RE = re.compile(r"([\w./-]+\.(?:txt|md|csv|json))", re.IGNORECASE)
_SYMBOL_OPS = {
    "+": "add",
    "-": "subtract",
    "*": "multiply",
    "×": "multiply",
    "/": "divide",
    "÷": "divide",
}


def _last_user_text(messages: list[LLMMessage]) -> str:
    for message in reversed(messages):
        if message.role == "user" and message.content:
            return message.content
    return ""


def _summarize_tool_result(content: str | None) -> LLMResponse:
    try:
        data = json.loads(content or "{}")
    except (json.JSONDecodeError, TypeError):
        return final_response(f"The tool returned: {content}")

    if isinstance(data, dict) and data.get("error"):
        return final_response(f"The tool reported an error: {data['error']}")
    if isinstance(data, dict) and "result" in data:
        return final_response(f"The result is {data['result']}.")
    if isinstance(data, dict) and "iso_timestamp" in data:
        return final_response(
            f"The current date/time in {data.get('timezone', 'UTC')} is {data['iso_timestamp']}."
        )
    if isinstance(data, dict) and "content" in data:
        return final_response(
            f"Contents of {data.get('filename', 'the file')}:\n\n{data['content']}"
        )
    return final_response("Tool result: " + json.dumps(data, default=str)[:1000])


def _route_user_text(text: str) -> LLMResponse:
    lowered = text.lower()
    numbers = _NUMBER_RE.findall(text)

    # Percentage change: "percentage increase from 80 to 100".
    if ("percent" in lowered or "%" in text) and len(numbers) >= 2:
        original, new = float(numbers[0]), float(numbers[1])
        return tool_call_response(
            "calculator",
            {"operation": "percentage_change", "a": original, "b": new},
        )

    # Square root.
    sqrt_match = re.search(r"sqrt(?:\s+of)?\s+(-?\d+(?:\.\d+)?)", lowered)
    if sqrt_match:
        return tool_call_response(
            "calculator", {"operation": "sqrt", "a": float(sqrt_match.group(1))}
        )

    # Explicit arithmetic with symbols.
    arithmetic = re.search(r"(-?\d+(?:\.\d+)?)\s*([+\-*/×÷])\s*(-?\d+(?:\.\d+)?)", text)
    if arithmetic:
        left, symbol, right = arithmetic.groups()
        operation = _SYMBOL_OPS[symbol]
        args: dict[str, Any] = {
            "operation": operation,
            "a": float(left),
            "b": float(right),
        }
        return tool_call_response("calculator", args)

    # Date/time.
    if any(word in lowered for word in ("date", "time", "clock", "today", "now", "timezone")):
        tz_match = re.search(r"\b([A-Za-z]+/[A-Za-z_]+)\b", text)
        timezone = tz_match.group(1) if tz_match else "UTC"
        return tool_call_response("date_time", {"timezone": timezone})

    # File reading.
    filename_match = _FILENAME_RE.search(text)
    if filename_match and any(
        word in lowered for word in ("read", "file", "open", "contents", "show")
    ):
        return tool_call_response("text_file_reader", {"filename": filename_match.group(1)})

    return final_response(
        "I can help with arithmetic (e.g. '2 + 3'), percentage change "
        "(e.g. 'percentage increase from 80 to 100'), current date/time, "
        "and reading files from your upload folder."
    )


async def _demo_brain(
    *,
    model: str,
    messages: list[LLMMessage],
    tools: list[dict[str, Any]],
) -> LLMResponse:
    # After a tool result, summarize it as the final answer.
    if messages and messages[-1].role == "tool":
        return _summarize_tool_result(messages[-1].content)
    return _route_user_text(_last_user_text(messages))


def build_demo_fake_provider() -> FakeLLMProvider:
    """A FakeLLMProvider with a deterministic rule-based default responder."""
    return FakeLLMProvider(default=_demo_brain)
