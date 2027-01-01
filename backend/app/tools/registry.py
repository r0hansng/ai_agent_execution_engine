"""In-memory tool registry with duplicate protection and schema export."""

from __future__ import annotations

from typing import Any

from ..core.exceptions import UnknownToolError
from .base import BaseTool
from .implementations.calculator import CalculatorTool
from .implementations.date_time import DateTimeTool
from .implementations.text_file_reader import TextFileReaderTool


class DuplicateToolError(Exception):
    """Raised when two tools register the same name."""


class ToolRegistry:
    """A simple named collection of :class:`BaseTool` instances."""

    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        if not getattr(tool, "name", ""):
            raise ValueError("Cannot register a tool without a name.")
        if tool.name in self._tools:
            raise DuplicateToolError(f"Tool '{tool.name}' is already registered.")
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def require(self, name: str) -> BaseTool:
        tool = self.get(name)
        if tool is None:
            raise UnknownToolError(f"Unknown tool '{name}'.")
        return tool

    def list_tools(self) -> list[BaseTool]:
        return [self._tools[name] for name in sorted(self._tools)]

    def names(self) -> list[str]:
        return sorted(self._tools)

    def schemas_for(self, tool_names: list[str]) -> list[dict[str, Any]]:
        """Return OpenAI function schemas for the given names.

        Names not present in the registry are skipped here; the orchestrator's
        tool policy is responsible for blocking calls to unknown tools.
        """
        schemas: list[dict[str, Any]] = []
        for name in tool_names:
            tool = self.get(name)
            if tool is not None:
                schemas.append(tool.function_schema())
        return schemas

    def public_metadata(self, tool: BaseTool) -> dict[str, Any]:
        return {
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.parameters_schema(),
            "timeout_seconds": tool.timeout_seconds,
            "retry_safe": tool.retry_safe,
        }


def build_default_registry() -> ToolRegistry:
    """Create a registry containing the three deterministic built-in tools."""
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(DateTimeTool())
    registry.register(TextFileReaderTool())
    return registry


# Process-wide default registry used by the API and executor.
tool_registry = build_default_registry()


def get_tool_registry() -> ToolRegistry:
    return tool_registry
