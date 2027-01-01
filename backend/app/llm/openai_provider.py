"""OpenAI Chat Completions adapter (the only module importing the SDK).

The adapter normalizes SDK objects into :class:`LLMResponse` and translates
SDK exceptions into the provider error hierarchy. No retry/backoff lives here
— that is the guardrails layer's responsibility.
"""

from __future__ import annotations

import json
from typing import Any

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncOpenAI,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    PermissionDeniedError,
    RateLimitError,
)

from ..core.config import get_settings
from ..core.exceptions import TokenBudgetExceededError
from .base import BaseLLMProvider
from .errors import (
    MalformedProviderResponseError,
    ProviderConfigError,
    ProviderConnectionError,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderServerError,
    ProviderTimeoutError,
)
from .schemas import LLMMessage, LLMResponse, ToolCall

settings = get_settings()


def _is_context_length_error(exc: BadRequestError) -> bool:
    code = getattr(exc, "code", None)
    if code == "context_length_exceeded":
        return True
    message = (getattr(exc, "message", "") or str(exc)).lower()
    return (
        "context_length" in message
        or "maximum context length" in message
        or "context window" in message
        or "too many tokens" in message
    )


def translate_openai_error(exc: Exception) -> Exception:
    """Translate an OpenAI SDK exception into a domain provider error."""
    request_id = getattr(exc, "request_id", None)
    if isinstance(exc, RateLimitError):
        return ProviderRateLimitError(
            "The model provider is rate limiting requests.",
            provider_request_id=request_id,
        )
    if isinstance(exc, APITimeoutError):
        return ProviderTimeoutError(
            "The model provider request timed out.",
            provider_request_id=request_id,
        )
    if isinstance(exc, APIConnectionError):
        return ProviderConnectionError(
            "Could not connect to the model provider.",
            provider_request_id=request_id,
        )
    if isinstance(exc, (AuthenticationError, PermissionDeniedError)):
        return ProviderConfigError(
            "The model provider credentials are invalid or unauthorized.",
            provider_request_id=request_id,
        )
    if isinstance(exc, BadRequestError):
        if _is_context_length_error(exc):
            return TokenBudgetExceededError("The model's context length was exceeded.")
        return ProviderRequestError(
            "The model provider rejected the request.",
            provider_request_id=request_id,
        )
    if isinstance(exc, InternalServerError):
        return ProviderServerError(
            "The model provider returned a server error.",
            provider_request_id=request_id,
        )
    if isinstance(exc, APIStatusError):
        status = getattr(exc, "status_code", None)
        if status == 429:
            return ProviderRateLimitError(
                "The model provider is rate limiting requests.",
                provider_request_id=request_id,
            )
        if status in (401, 403):
            return ProviderConfigError(
                "The model provider credentials are invalid or unauthorized.",
                provider_request_id=request_id,
            )
        if status is not None and 500 <= status < 600:
            return ProviderServerError(
                "The model provider returned a server error.",
                provider_request_id=request_id,
            )
        return ProviderRequestError(
            "The model provider returned an error response.",
            provider_request_id=request_id,
        )
    # Unknown error: do not pretend it is retryable.
    return ProviderRequestError("The model provider call failed.")


def _to_openai_messages(messages: list[LLMMessage]) -> list[dict[str, Any]]:
    converted: list[dict[str, Any]] = []
    for message in messages:
        if message.role in ("system", "user"):
            converted.append({"role": message.role, "content": message.content or ""})
        elif message.role == "assistant":
            entry: dict[str, Any] = {"role": "assistant", "content": message.content}
            if message.tool_calls:
                entry["tool_calls"] = [
                    {
                        "id": call.call_id,
                        "type": "function",
                        "function": {
                            "name": call.name,
                            "arguments": json.dumps(call.arguments, ensure_ascii=False),
                        },
                    }
                    for call in message.tool_calls
                ]
            converted.append(entry)
        elif message.role == "tool":
            converted.append(
                {
                    "role": "tool",
                    "tool_call_id": message.tool_call_id,
                    "content": message.content or "",
                }
            )
    return converted


class OpenAIProvider(BaseLLMProvider):
    """Chat Completions implementation of :class:`BaseLLMProvider`."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        client: AsyncOpenAI | None = None,
    ) -> None:
        if client is not None:
            self._client = client
            return

        key = api_key or settings.openai_api_key
        if not key:
            raise ProviderConfigError("OPENAI_API_KEY is not configured for the OpenAI provider.")
        resolved_base_url = (base_url or settings.openai_base_url or "").strip() or None
        # Retries are owned by app.guardrails.retry; disable SDK-level retries.
        kwargs: dict[str, Any] = {"api_key": key, "max_retries": 0}
        if resolved_base_url is not None:
            kwargs["base_url"] = resolved_base_url
        self._client = AsyncOpenAI(**kwargs)

    async def generate(
        self,
        *,
        model: str,
        messages: list[LLMMessage],
        tools: list[dict[str, Any]],
        timeout_seconds: float,
    ) -> LLMResponse:
        openai_messages = _to_openai_messages(messages)
        try:
            completion = await self._client.chat.completions.create(
                model=model,
                messages=openai_messages,
                tools=tools or None,
                tool_choice="auto" if tools else None,
                timeout=timeout_seconds,
            )
        except Exception as exc:
            raise translate_openai_error(exc) from exc

        return self._normalize(completion)

    @staticmethod
    def _normalize(completion: Any) -> LLMResponse:
        if not getattr(completion, "choices", None):
            raise MalformedProviderResponseError("The model response contained no choices.")

        choice = completion.choices[0]
        message = getattr(choice, "message", None)
        if message is None:
            raise MalformedProviderResponseError("The model response choice had no message.")

        usage = getattr(completion, "usage", None)
        input_tokens = getattr(usage, "prompt_tokens", None)
        if input_tokens is None:
            input_tokens = getattr(usage, "input_tokens", None)
        output_tokens = getattr(usage, "completion_tokens", None)
        if output_tokens is None:
            output_tokens = getattr(usage, "output_tokens", None)

        request_id = getattr(completion, "id", None)
        if not request_id:
            request_id = getattr(completion, "_request_id", None)

        raw_tool_calls = getattr(message, "tool_calls", None)
        if raw_tool_calls:
            tool_calls: list[ToolCall] = []
            for raw_call in raw_tool_calls:
                function = getattr(raw_call, "function", None)
                raw_arguments = getattr(function, "arguments", "") or "{}"
                try:
                    arguments = json.loads(raw_arguments)
                except (json.JSONDecodeError, TypeError) as exc:
                    raise MalformedProviderResponseError(
                        "The model returned tool arguments that were not valid JSON."
                    ) from exc
                if not isinstance(arguments, dict):
                    raise MalformedProviderResponseError(
                        "The model returned tool arguments that were not a JSON object."
                    )
                tool_calls.append(
                    ToolCall(
                        call_id=getattr(raw_call, "id", "") or "call_unknown",
                        name=getattr(function, "name", "") or "",
                        arguments=arguments,
                    )
                )
            return LLMResponse(
                is_final=False,
                content=getattr(message, "content", None),
                tool_calls=tool_calls,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                provider_request_id=request_id,
            )

        content = getattr(message, "content", None)
        if content is None or not str(content).strip():
            raise MalformedProviderResponseError("The model returned an empty final response.")

        return LLMResponse(
            is_final=True,
            content=content,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            provider_request_id=request_id,
        )
