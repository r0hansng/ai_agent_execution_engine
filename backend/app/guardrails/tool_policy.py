"""Tool existence, agent allowlist, and argument validation policy."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ValidationError

from ..core.exceptions import (
    ToolArgumentValidationError,
    ToolNotAllowedError,
    UnknownToolError,
)
from ..tools.base import BaseTool
from ..tools.registry import ToolRegistry


def _format_validation_error(error: ValidationError) -> str:
    parts: list[str] = []
    for detail in error.errors()[:5]:
        location = ".".join(str(part) for part in detail.get("loc", ()) if part != "model")
        message = detail.get("msg", "invalid value")
        parts.append(f"{location}: {message}" if location else message)
    return "Invalid tool arguments — " + "; ".join(parts)


def validate_tool_call(
    *,
    registry: ToolRegistry,
    enabled_tool_names: list[str] | set[str],
    tool_name: str,
    raw_arguments: dict[str, Any] | None,
) -> tuple[BaseTool, BaseModel]:
    """Validate a model-requested tool call.

    Order: registered -> allowed for agent -> arguments valid.

    Raises:
        UnknownToolError: name not in the registry.
        ToolNotAllowedError: tool exists but is not enabled for the agent.
        ToolArgumentValidationError: arguments fail the tool schema.
    """
    tool = registry.get(tool_name)
    if tool is None:
        raise UnknownToolError(f"Unknown tool '{tool_name}'.")

    if tool_name not in set(enabled_tool_names):
        raise ToolNotAllowedError(f"Tool '{tool_name}' is not enabled for this agent.")

    try:
        arguments = tool.args_schema.model_validate(raw_arguments or {})
    except ValidationError as exc:
        raise ToolArgumentValidationError(_format_validation_error(exc)) from exc

    return tool, arguments
