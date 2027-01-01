"""Unit tests for the execution status state machine."""

from __future__ import annotations

import pytest

from app.core.exceptions import InvalidStateTransitionError
from app.engine.lifecycle import (
    ALLOWED_TRANSITIONS,
    ExecutionStatus,
    can_transition,
    validate_transition,
)


def test_happy_path_transitions_allowed() -> None:
    assert can_transition("queued", "running")
    assert can_transition("running", "completed")
    validate_transition(ExecutionStatus.RUNNING, ExecutionStatus.FAILED)
    validate_transition("running", "timed_out")
    validate_transition("running", "cancelled")


def test_terminal_states_have_no_outgoing() -> None:
    for terminal in (
        ExecutionStatus.COMPLETED,
        ExecutionStatus.FAILED,
        ExecutionStatus.TIMED_OUT,
        ExecutionStatus.CANCELLED,
    ):
        assert ALLOWED_TRANSITIONS[terminal] == set()
        assert can_transition(terminal, ExecutionStatus.RUNNING) is False


def test_illegal_transition_raises() -> None:
    with pytest.raises(InvalidStateTransitionError):
        validate_transition(ExecutionStatus.QUEUED, ExecutionStatus.COMPLETED)

    with pytest.raises(InvalidStateTransitionError):
        validate_transition(ExecutionStatus.COMPLETED, ExecutionStatus.RUNNING)

    with pytest.raises(InvalidStateTransitionError):
        validate_transition("failed", "running")


def test_string_and_enum_inputs_equivalent() -> None:
    assert can_transition("queued", ExecutionStatus.RUNNING)
    assert can_transition(ExecutionStatus.QUEUED, "running")
