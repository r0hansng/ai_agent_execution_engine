"""Unit tests for the OpenAI provider adapter using a stub async client.

No network calls and no real API key are used.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from openai import (
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    RateLimitError,
)

from app.core.exceptions import TokenBudgetExceededError
from app.llm.errors import (
    MalformedProviderResponseError,
    ProviderConfigError,
    ProviderConnectionError,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderServerError,
    ProviderTimeoutError,
)
from app.llm.openai_provider import OpenAIProvider, _to_openai_messages
from app.llm.schemas import LLMMessage, ToolCall


# --------------------------------------------------------------------------- #
# Stub SDK object builders
# --------------------------------------------------------------------------- #
def _tool_call(call_id: str, name: str, arguments: str) -> SimpleNamespace:
    return SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(name=name, arguments=arguments),
    )


def _completion(
    *,
    content: str | None = None,
    tool_calls: list[Any] | None = None,
    prompt_tokens: int = 12,
    completion_tokens: int = 7,
    completion_id: str = "chatcmpl-test",
) -> SimpleNamespace:
    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    choice = SimpleNamespace(message=message, finish_reason="stop")
    usage = SimpleNamespace(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens)
    return SimpleNamespace(id=completion_id, choices=[choice], usage=usage, model="gpt-4o-mini")


def _provider(
    *, result: Any = None, exc: Exception | None = None
) -> tuple[OpenAIProvider, AsyncMock]:
    create = AsyncMock()
    if exc is not None:
        create.side_effect = exc
    else:
        create.return_value = result
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    return OpenAIProvider(client=client), create


def _sdk_error(error_cls: type[Exception], **attrs: Any) -> Exception:
    error = error_cls.__new__(error_cls)
    Exception.__init__(error, attrs.get("message", "sdk error"))
    for key, value in attrs.items():
        setattr(error, key, value)
    return error


_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "calculator",
            "description": "Calculate",
            "parameters": {"type": "object", "properties": {}},
        },
    }
]


# --------------------------------------------------------------------------- #
# Normalization
# --------------------------------------------------------------------------- #
async def test_parses_final_text_response() -> None:
    completion = _completion(content="The answer is 42.")
    provider, create = _provider(result=completion)

    response = await provider.generate(
        model="gpt-4o-mini",
        messages=[LLMMessage(role="user", content="hi")],
        tools=[],
        timeout_seconds=30,
    )

    assert response.is_final is True
    assert response.content == "The answer is 42."
    assert response.tool_calls == []
    assert response.input_tokens == 12
    assert response.output_tokens == 7
    assert response.provider_request_id == "chatcmpl-test"

    kwargs = create.await_args.kwargs
    assert kwargs["model"] == "gpt-4o-mini"
    assert kwargs["timeout"] == 30
    assert kwargs["tools"] is None  # empty tool list -> omitted


async def test_parses_single_tool_call() -> None:
    completion = _completion(
        content=None,
        tool_calls=[_tool_call("call_1", "calculator", '{"operation":"add","a":2,"b":3}')],
    )
    provider, _ = _provider(result=completion)

    response = await provider.generate(
        model="gpt-4o-mini",
        messages=[LLMMessage(role="user", content="2+3")],
        tools=_TOOLS,
        timeout_seconds=30,
    )

    assert response.is_final is False
    assert len(response.tool_calls) == 1
    call = response.tool_calls[0]
    assert call.call_id == "call_1"
    assert call.name == "calculator"
    assert call.arguments == {"operation": "add", "a": 2, "b": 3}


async def test_parses_multiple_tool_calls_in_order() -> None:
    completion = _completion(
        tool_calls=[
            _tool_call("c1", "calculator", '{"operation":"sqrt","a":9}'),
            _tool_call("c2", "date_time", '{"timezone":"UTC"}'),
        ]
    )
    provider, _ = _provider(result=completion)

    response = await provider.generate(model="m", messages=[], tools=_TOOLS, timeout_seconds=10)

    assert [c.name for c in response.tool_calls] == ["calculator", "date_time"]
    assert [c.call_id for c in response.tool_calls] == ["c1", "c2"]


async def test_malformed_tool_arguments_raise() -> None:
    completion = _completion(tool_calls=[_tool_call("c1", "calculator", "{not valid json")])
    provider, _ = _provider(result=completion)

    with pytest.raises(MalformedProviderResponseError):
        await provider.generate(model="m", messages=[], tools=_TOOLS, timeout_seconds=10)


async def test_non_object_tool_arguments_raise() -> None:
    completion = _completion(tool_calls=[_tool_call("c1", "t", "[1,2,3]")])
    provider, _ = _provider(result=completion)

    with pytest.raises(MalformedProviderResponseError):
        await provider.generate(model="m", messages=[], tools=_TOOLS, timeout_seconds=10)


async def test_empty_final_content_raises() -> None:
    provider, _ = _provider(result=_completion(content="   "))
    with pytest.raises(MalformedProviderResponseError):
        await provider.generate(model="m", messages=[], tools=[], timeout_seconds=10)


async def test_no_choices_raises() -> None:
    provider, _ = _provider(result=SimpleNamespace(id="x", choices=[], usage=None))
    with pytest.raises(MalformedProviderResponseError):
        await provider.generate(model="m", messages=[], tools=[], timeout_seconds=10)


# --------------------------------------------------------------------------- #
# Request conversion
# --------------------------------------------------------------------------- #
def test_to_openai_messages_serializes_tool_calls_and_results() -> None:
    messages = [
        LLMMessage(role="system", content="sys"),
        LLMMessage(role="user", content="calc"),
        LLMMessage(
            role="assistant",
            content=None,
            tool_calls=[ToolCall(call_id="c1", name="calculator", arguments={"a": 1})],
        ),
        LLMMessage(
            role="tool",
            content='{"result": 2}',
            tool_call_id="c1",
            tool_name="calculator",
        ),
    ]

    converted = _to_openai_messages(messages)

    assert converted[0] == {"role": "system", "content": "sys"}
    assert converted[1] == {"role": "user", "content": "calc"}
    assistant = converted[2]
    assert assistant["role"] == "assistant"
    assert assistant["tool_calls"][0]["id"] == "c1"
    assert assistant["tool_calls"][0]["function"]["name"] == "calculator"
    assert assistant["tool_calls"][0]["function"]["arguments"] == '{"a": 1}'
    assert converted[3] == {
        "role": "tool",
        "tool_call_id": "c1",
        "content": '{"result": 2}',
    }


# --------------------------------------------------------------------------- #
# Error translation through generate()
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "sdk_error,domain_error,retryable",
    [
        (
            _sdk_error(RateLimitError, message="429", status_code=429),
            ProviderRateLimitError,
            True,
        ),
        (
            _sdk_error(APITimeoutError, message="timeout"),
            ProviderTimeoutError,
            True,
        ),
        (
            _sdk_error(APIConnectionError, message="conn"),
            ProviderConnectionError,
            True,
        ),
        (
            _sdk_error(AuthenticationError, message="bad key", status_code=401),
            ProviderConfigError,
            False,
        ),
        (
            _sdk_error(InternalServerError, message="500", status_code=500),
            ProviderServerError,
            True,
        ),
        (
            _sdk_error(
                BadRequestError,
                message="context length",
                code="context_length_exceeded",
                status_code=400,
            ),
            TokenBudgetExceededError,
            None,
        ),
        (
            _sdk_error(BadRequestError, message="bad", code="invalid", status_code=400),
            ProviderRequestError,
            False,
        ),
    ],
)
async def test_sdk_errors_are_translated(
    sdk_error: Exception, domain_error: type[Exception], retryable: bool | None
) -> None:
    provider, _ = _provider(exc=sdk_error)
    with pytest.raises(domain_error) as exc_info:
        await provider.generate(model="m", messages=[], tools=[], timeout_seconds=10)
    if retryable is not None:
        assert exc_info.value.retryable is retryable
