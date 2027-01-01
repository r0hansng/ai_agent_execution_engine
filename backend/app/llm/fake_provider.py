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
