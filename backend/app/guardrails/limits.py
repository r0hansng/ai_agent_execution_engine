"""Deadline and token-budget checks."""

from __future__ import annotations

import time

from ..core.exceptions import ExecutionTimeoutError, TokenBudgetExceededError


def remaining_seconds(deadline: float) -> float:
    """Seconds left until a monotonic deadline (negative if overdue)."""
    return deadline - time.monotonic()


def ensure_time_remaining(deadline: float) -> None:
    """Raise :class:`ExecutionTimeoutError` if the deadline has passed."""
    if remaining_seconds(deadline) <= 0:
        raise ExecutionTimeoutError("The execution exceeded its time limit.")


def token_budget_exceeded(
    budget: int | None,
    input_tokens: int | None,
    output_tokens: int | None,
) -> bool:
    """Return True only when measured usage exceeds a configured budget.

    Per D-09, missing usage (both ``None``) is treated as unmeasured and does
    NOT fabricate token counts or trip the budget.
    """
    if not budget:
        return False
    if input_tokens is None and output_tokens is None:
        return False
    used = (input_tokens or 0) + (output_tokens or 0)
    return used > budget


def ensure_token_budget(
    budget: int | None,
    input_tokens: int | None,
    output_tokens: int | None,
) -> None:
    if token_budget_exceeded(budget, input_tokens, output_tokens):
        raise TokenBudgetExceededError(f"The execution exceeded its token budget of {budget}.")
