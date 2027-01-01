"""Safe arithmetic calculator.

All operations are explicit Python branches — there is deliberately NO use of
``eval``/``exec``. NaN/Infinity, division by zero, negative square roots, and
absurd exponents are rejected.
"""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ...core.exceptions import ToolExecutionError
from ..base import BaseTool, ToolContext

Operation = Literal[
    "add",
    "subtract",
    "multiply",
    "divide",
    "power",
    "sqrt",
    "percentage_change",
]

#: Cap exponent magnitude to avoid huge/overflowing powers.
MAX_EXPONENT_ABS = 100.0


class CalculatorArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation: Operation
    a: float = Field(..., description="First operand (or value for sqrt).")
    b: float | None = Field(
        default=None,
        description="Second operand (or the new value for percentage_change).",
    )

    @field_validator("a", "b")
    @classmethod
    def _must_be_finite(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("operands must be finite numbers")
        return value


class CalculatorTool(BaseTool):
    name = "calculator"
    description = (
        "Perform exact basic arithmetic: add, subtract, multiply, divide, "
        "power, square root (sqrt), or percentage_change (a=original, b=new). "
        "Do not use for symbolic math."
    )
    args_schema = CalculatorArgs
    timeout_seconds = 5
    retry_safe = True

    async def execute(self, arguments: CalculatorArgs, context: ToolContext) -> dict:
        op = arguments.operation
        a = arguments.a
        b = arguments.b

        if op == "sqrt":
            if a < 0:
                raise ToolExecutionError("Cannot calculate the square root of a negative number.")
            result = math.sqrt(a)
            return self._result(op, result)

        if b is None:
            raise ToolExecutionError(f"Operation '{op}' requires a second operand 'b'.")

        if op == "add":
            result = a + b
        elif op == "subtract":
            result = a - b
        elif op == "multiply":
            result = a * b
        elif op == "divide":
            if b == 0:
                raise ToolExecutionError("Division by zero is not allowed.")
            result = a / b
        elif op == "power":
            if abs(b) > MAX_EXPONENT_ABS:
                raise ToolExecutionError(f"Exponent magnitude is capped at {MAX_EXPONENT_ABS:g}.")
            try:
                result = a**b
            except (OverflowError, ZeroDivisionError) as exc:
                raise ToolExecutionError("The power operation produced an invalid result.") from exc
        elif op == "percentage_change":
            if a == 0:
                raise ToolExecutionError(
                    "Percentage change is undefined when the original value is zero."
                )
            result = ((b - a) / a) * 100.0
        else:  # pragma: no cover - Literal makes this unreachable
            raise ToolExecutionError(f"Unsupported operation '{op}'.")

        if not math.isfinite(result):
            raise ToolExecutionError("The calculation produced a non-finite result.")

        return self._result(op, result)

    @staticmethod
    def _result(operation: str, result: float) -> dict:
        # Normalize integral floats (e.g. 25.0) to ints for cleaner output.
        if isinstance(result, float) and result.is_integer():
            value: int | float = int(result)
        else:
            value = round(result, 10) if isinstance(result, float) else result
        return {"operation": operation, "result": value}
