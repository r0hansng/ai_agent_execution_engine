"""Agent request/response schemas with strict validation bounds."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from ..core.constants import (
    AGENT_DESCRIPTION_MAX_LENGTH,
    AGENT_NAME_MAX_LENGTH,
    AGENT_NAME_MIN_LENGTH,
    DEFAULT_AGENT_MAX_ITERATIONS,
    DEFAULT_AGENT_TIMEOUT_SECONDS,
    MAX_AGENT_ITERATIONS,
    MAX_AGENT_TIMEOUT_SECONDS,
    MAX_ENABLED_TOOLS,
    MAX_TOKEN_BUDGET,
    MIN_AGENT_ITERATIONS,
    MIN_AGENT_TIMEOUT_SECONDS,
    MIN_TOKEN_BUDGET,
    MODEL_NAME_MAX_LENGTH,
    SYSTEM_PROMPT_MAX_LENGTH,
    SYSTEM_PROMPT_MIN_LENGTH,
)

_TOOL_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,99}$")


def _strip_nonempty(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("value must not be empty or only whitespace")
    return value


def _strip_or_empty(value: str) -> str:
    return value.strip()


def _validate_tool_name(value: str) -> str:
    value = value.strip()
    if not _TOOL_NAME_RE.fullmatch(value):
        raise ValueError(
            "tool names must be lowercase snake_case starting with a letter (a-z, 0-9, underscore)"
        )
    return value


def _dedupe_tool_names(names: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for name in names:
        if name not in seen:
            seen.add(name)
            ordered.append(name)
    return ordered


NameStr = Annotated[
    str,
    Field(min_length=AGENT_NAME_MIN_LENGTH, max_length=AGENT_NAME_MAX_LENGTH),
    AfterValidator(_strip_nonempty),
]
PromptStr = Annotated[
    str,
    Field(min_length=SYSTEM_PROMPT_MIN_LENGTH, max_length=SYSTEM_PROMPT_MAX_LENGTH),
    AfterValidator(_strip_nonempty),
]
DescriptionStr = Annotated[
    str,
    Field(max_length=AGENT_DESCRIPTION_MAX_LENGTH),
    AfterValidator(_strip_or_empty),
]
ModelStr = Annotated[
    str,
    Field(min_length=1, max_length=MODEL_NAME_MAX_LENGTH),
    AfterValidator(_strip_nonempty),
]
ToolName = Annotated[str, AfterValidator(_validate_tool_name)]
ToolNameList = Annotated[list[ToolName], AfterValidator(_dedupe_tool_names)]


class AgentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: NameStr
    system_prompt: PromptStr
    model: ModelStr
    description: DescriptionStr = ""
    max_iterations: int = Field(
        default=DEFAULT_AGENT_MAX_ITERATIONS,
        ge=MIN_AGENT_ITERATIONS,
        le=MAX_AGENT_ITERATIONS,
    )
    timeout_seconds: int = Field(
        default=DEFAULT_AGENT_TIMEOUT_SECONDS,
        ge=MIN_AGENT_TIMEOUT_SECONDS,
        le=MAX_AGENT_TIMEOUT_SECONDS,
    )
    token_budget: int | None = Field(default=None, ge=MIN_TOKEN_BUDGET, le=MAX_TOKEN_BUDGET)
    is_enabled: bool = True
    enabled_tools: ToolNameList = Field(default_factory=list, max_length=MAX_ENABLED_TOOLS)


class AgentUpdate(BaseModel):
    """Partial update; every field is optional but supplied values are validated."""

    model_config = ConfigDict(extra="forbid")

    name: NameStr | None = None
    description: DescriptionStr | None = None
    system_prompt: PromptStr | None = None
    model: ModelStr | None = None
    max_iterations: int | None = Field(
        default=None, ge=MIN_AGENT_ITERATIONS, le=MAX_AGENT_ITERATIONS
    )
    timeout_seconds: int | None = Field(
        default=None, ge=MIN_AGENT_TIMEOUT_SECONDS, le=MAX_AGENT_TIMEOUT_SECONDS
    )
    token_budget: int | None = Field(default=None, ge=MIN_TOKEN_BUDGET, le=MAX_TOKEN_BUDGET)
    is_enabled: bool | None = None
    enabled_tools: ToolNameList | None = Field(default=None, max_length=MAX_ENABLED_TOOLS)


class AgentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    system_prompt: str
    model: str
    max_iterations: int
    timeout_seconds: int
    token_budget: int | None
    is_enabled: bool
    enabled_tools: list[str]
    created_at: datetime
    updated_at: datetime
