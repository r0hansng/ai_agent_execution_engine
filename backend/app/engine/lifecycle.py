"""Execution status state machine — the single source of truth for transitions."""

from __future__ import annotations

import enum

from ..core.exceptions import InvalidStateTransitionError


class ExecutionStatus(enum.StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    CANCELLED = "cancelled"


ALLOWED_TRANSITIONS: dict[ExecutionStatus, set[ExecutionStatus]] = {
    ExecutionStatus.QUEUED: {
        ExecutionStatus.RUNNING,
        ExecutionStatus.CANCELLED,
    },
    ExecutionStatus.RUNNING: {
        ExecutionStatus.COMPLETED,
        ExecutionStatus.FAILED,
        ExecutionStatus.TIMED_OUT,
        ExecutionStatus.CANCELLED,
    },
    # Terminal states have no outgoing transitions.
    ExecutionStatus.COMPLETED: set(),
    ExecutionStatus.FAILED: set(),
    ExecutionStatus.TIMED_OUT: set(),
    ExecutionStatus.CANCELLED: set(),
}


def _as_status(value: ExecutionStatus | str) -> ExecutionStatus:
    if isinstance(value, ExecutionStatus):
        return value
    return ExecutionStatus(value)


def can_transition(current: ExecutionStatus | str, target: ExecutionStatus | str) -> bool:
    current_status = _as_status(current)
    target_status = _as_status(target)
    return target_status in ALLOWED_TRANSITIONS.get(current_status, set())


def validate_transition(current: ExecutionStatus | str, target: ExecutionStatus | str) -> None:
    """Raise :class:`InvalidStateTransitionError` for illegal transitions."""
    current_status = _as_status(current)
    target_status = _as_status(target)
    if target_status not in ALLOWED_TRANSITIONS.get(current_status, set()):
        raise InvalidStateTransitionError(
            f"Illegal execution transition: {current_status.value} -> {target_status.value}."
        )
