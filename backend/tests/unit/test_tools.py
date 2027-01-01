"""Unit tests for the three safe built-in tools."""

from __future__ import annotations

import uuid

import pytest
from pydantic import ValidationError

from app.core.exceptions import ToolExecutionError
from app.tools.base import ToolContext
from app.tools.implementations.calculator import CalculatorArgs, CalculatorTool
from app.tools.implementations.date_time import DateTimeArgs, DateTimeTool
from app.tools.implementations.text_file_reader import (
    TextFileReaderArgs,
    TextFileReaderTool,
)


@pytest.fixture
def context(tmp_path) -> ToolContext:
    return ToolContext(user_id=uuid.uuid4(), execution_id=uuid.uuid4(), upload_dir=tmp_path)


# --------------------------------------------------------------------------- #
# Calculator
# --------------------------------------------------------------------------- #
async def test_calculator_basic_operations(context: ToolContext) -> None:
    tool = CalculatorTool()

    cases = [
        ("add", {"a": 2, "b": 3}, 5),
        ("subtract", {"a": 10, "b": 4}, 6),
        ("multiply", {"a": 3, "b": 4}, 12),
        ("divide", {"a": 20, "b": 4}, 5),
        ("power", {"a": 2, "b": 10}, 1024),
    ]
    for operation, params, expected in cases:
        args = CalculatorArgs(operation=operation, **params)
        result = await tool.execute(args, context)
        assert result["result"] == expected, operation


async def test_calculator_sqrt(context: ToolContext) -> None:
    result = await CalculatorTool().execute(CalculatorArgs(operation="sqrt", a=9), context)
    assert result["result"] == 3


async def test_calculator_percentage_change(context: ToolContext) -> None:
    result = await CalculatorTool().execute(
        CalculatorArgs(operation="percentage_change", a=80, b=100), context
    )
    assert result["result"] == 25.0


async def test_calculator_divide_by_zero(context: ToolContext) -> None:
    with pytest.raises(ToolExecutionError):
        await CalculatorTool().execute(CalculatorArgs(operation="divide", a=1, b=0), context)


async def test_calculator_sqrt_negative(context: ToolContext) -> None:
    with pytest.raises(ToolExecutionError):
        await CalculatorTool().execute(CalculatorArgs(operation="sqrt", a=-4), context)


async def test_calculator_percentage_change_zero_base(context: ToolContext) -> None:
    with pytest.raises(ToolExecutionError):
        await CalculatorTool().execute(
            CalculatorArgs(operation="percentage_change", a=0, b=10), context
        )


async def test_calculator_rejects_huge_exponent(context: ToolContext) -> None:
    with pytest.raises(ToolExecutionError):
        await CalculatorTool().execute(CalculatorArgs(operation="power", a=2, b=10_000), context)


def test_calculator_rejects_non_finite_and_extra_args() -> None:
    with pytest.raises(ValidationError):
        CalculatorArgs(operation="add", a=float("nan"), b=1)
    with pytest.raises(ValidationError):
        CalculatorArgs.model_validate({"operation": "add", "a": 1, "b": 2, "evil": True})


# --------------------------------------------------------------------------- #
# Date/time
# --------------------------------------------------------------------------- #
async def test_date_time_default_utc(context: ToolContext) -> None:
    result = await DateTimeTool().execute(DateTimeArgs(), context)
    assert result["timezone"] == "UTC"
    assert "T" in result["iso_timestamp"]
    assert result["date"]
    assert result["time"]


async def test_date_time_valid_timezone(context: ToolContext) -> None:
    args = DateTimeArgs(timezone="Asia/Kolkata")
    result = await DateTimeTool().execute(args, context)
    assert result["timezone"] == "Asia/Kolkata"


def test_date_time_invalid_timezone_rejected() -> None:
    with pytest.raises(ValidationError):
        DateTimeArgs(timezone="Mars/Olympus")


# --------------------------------------------------------------------------- #
# Text file reader
# --------------------------------------------------------------------------- #
def _user_dir(context: ToolContext) -> object:
    from pathlib import Path

    path = Path(context.upload_dir) / str(context.user_id)
    path.mkdir(parents=True, exist_ok=True)
    return path


async def test_text_reader_reads_allowed_file(context: ToolContext) -> None:
    user_dir = _user_dir(context)
    (user_dir / "notes.txt").write_text("hello world", encoding="utf-8")

    result = await TextFileReaderTool().execute(TextFileReaderArgs(filename="notes.txt"), context)
    assert result["content"] == "hello world"
    assert result["truncated"] is False
    assert result["bytes_read"] == len("hello world")


async def test_text_reader_allows_subdirectory(context: ToolContext) -> None:
    user_dir = _user_dir(context)
    sub = user_dir / "reports"
    sub.mkdir()
    (sub / "q1.md").write_text("# Q1", encoding="utf-8")

    result = await TextFileReaderTool().execute(
        TextFileReaderArgs(filename="reports/q1.md"), context
    )
    assert "# Q1" in result["content"]


async def test_text_reader_blocks_path_traversal(context: ToolContext) -> None:
    _user_dir(context)
    with pytest.raises(ToolExecutionError, match="escapes"):
        await TextFileReaderTool().execute(
            TextFileReaderArgs(filename="../../../../etc/passwd"), context
        )


async def test_text_reader_blocks_absolute_path(context: ToolContext) -> None:
    _user_dir(context)
    with pytest.raises(ToolExecutionError, match="escapes"):
        await TextFileReaderTool().execute(TextFileReaderArgs(filename="/etc/passwd"), context)


async def test_text_reader_blocks_bad_extension(context: ToolContext) -> None:
    _user_dir(context)
    with pytest.raises(ToolExecutionError, match="not allowed"):
        await TextFileReaderTool().execute(TextFileReaderArgs(filename="script.sh"), context)


async def test_text_reader_missing_file(context: ToolContext) -> None:
    _user_dir(context)
    with pytest.raises(ToolExecutionError, match="not found"):
        await TextFileReaderTool().execute(TextFileReaderArgs(filename="missing.txt"), context)


async def test_text_reader_truncates_long_content(
    context: ToolContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.tools.implementations import text_file_reader as module

    _user_dir(context)
    (context.upload_dir / str(context.user_id) / "big.txt").write_text("x" * 1000, encoding="utf-8")
    monkeypatch.setattr(module.settings, "max_tool_output_chars", 50)

    result = await TextFileReaderTool().execute(TextFileReaderArgs(filename="big.txt"), context)
    assert result["truncated"] is True
    assert len(result["content"]) == 50
