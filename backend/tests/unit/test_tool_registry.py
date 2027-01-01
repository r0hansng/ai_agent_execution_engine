"""Unit tests for the tool registry and schema export."""

from __future__ import annotations

import pytest
from pydantic import BaseModel

from app.core.exceptions import UnknownToolError
from app.tools.base import BaseTool, ToolContext
from app.tools.registry import DuplicateToolError, ToolRegistry, build_default_registry


class _DummyArgs(BaseModel):
    value: int


class _DummyTool(BaseTool):
    name = "dummy"
    description = "A dummy tool."
    args_schema = _DummyArgs

    async def execute(self, arguments: _DummyArgs, context: ToolContext) -> dict:
        return {"value": arguments.value}


def test_register_get_and_list_sorted() -> None:
    registry = ToolRegistry()
    tool = _DummyTool()
    registry.register(tool)

    assert registry.get("dummy") is tool
    assert registry.names() == ["dummy"]
    assert registry.list_tools()[0] is tool


def test_duplicate_registration_rejected() -> None:
    registry = ToolRegistry()
    registry.register(_DummyTool())
    with pytest.raises(DuplicateToolError):
        registry.register(_DummyTool())


def test_get_unknown_returns_none_and_require_raises() -> None:
    registry = ToolRegistry()
    assert registry.get("nope") is None
    with pytest.raises(UnknownToolError):
        registry.require("nope")


def test_schemas_for_wraps_openai_function_format() -> None:
    registry = ToolRegistry()
    registry.register(_DummyTool())

    schemas = registry.schemas_for(["dummy", "missing"])
    assert len(schemas) == 1  # unknown names are skipped in schema export
    schema = schemas[0]
    assert schema["type"] == "function"
    assert schema["function"]["name"] == "dummy"
    assert schema["function"]["description"] == "A dummy tool."
    assert schema["function"]["parameters"]["properties"]["value"]["type"] == "integer"


def test_default_registry_has_three_builtins() -> None:
    registry = build_default_registry()
    assert registry.names() == [
        "calculator",
        "date_time",
        "text_file_reader",
    ]
    for tool in registry.list_tools():
        assert tool.description
        assert tool.parameters_schema()["type"] == "object"
