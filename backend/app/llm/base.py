"""Abstract LLM provider contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from .schemas import LLMMessage, LLMResponse


class BaseLLMProvider(ABC):
    """Every provider (OpenAI, fake, future) implements this one method."""

    @abstractmethod
    async def generate(
        self,
        *,
        model: str,
        messages: list[LLMMessage],
        tools: list[dict[str, Any]],
        timeout_seconds: float,
    ) -> LLMResponse:
        """Return the next model completion for the conversation."""
        raise NotImplementedError
