"""Provider-neutral LLM request/response schemas.

These are the ONLY types that cross the boundary between the engine and an
LLM provider, so the orchestrator never imports an SDK-specific object.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

Role = Literal["system", "user", "assistant", "tool"]


class ToolCall(BaseModel):
    """A single tool/function call requested by the model."""

    call_id: str
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class LLMMessage(BaseModel):
    """A normalized chat message."""

    role: Role
    content: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    # For role == "tool": links the result to the originating call.
    tool_call_id: str | None = None
    tool_name: str | None = None


class LLMResponse(BaseModel):
    """A normalized provider completion."""

    is_final: bool
    content: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    input_tokens: int | None = None
    output_tokens: int | None = None
    provider_request_id: str | None = None
