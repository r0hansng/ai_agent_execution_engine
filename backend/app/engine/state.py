"""In-memory execution state, run configuration, and the trace-sink contract.

The orchestrator depends on the :class:`TraceSink` protocol rather than the
database, which keeps it free of SQLAlchemy/FastAPI imports. The executor
provides a PostgreSQL-backed sink; unit tests provide an in-memory sink.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Protocol

from ..llm.schemas import LLMMessage
from .lifecycle import ExecutionStatus


@dataclass(frozen=True)
class AgentRunConfig:
    """The agent fields the engine needs (detached from the ORM)."""

    agent_id: uuid.UUID | None
    name: str
    system_prompt: str
    model: str
    max_iterations: int
    timeout_seconds: int
    token_budget: int | None
    enabled_tools: list[str]


@dataclass
class ExecutionState:
    """Mutable runtime state for one orchestrator run."""

    execution_id: uuid.UUID
    user_id: uuid.UUID
    messages: list[LLMMessage]
    deadline: float
    iteration: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    llm_call_count: int = 0
    tool_call_count: int = 0

    def remaining_seconds(self) -> float:
        return self.deadline - time.monotonic()


@dataclass
class StepRecord:
    """A trace step to persist (sequence/timestamps assigned by the sink)."""

    step_type: str
    status: str
    tool_name: str | None = None
    input_preview: Any = None
    output_preview: Any = None
    error_code: str | None = None
    error_message: str | None = None
    duration_ms: int | None = None


@dataclass
class ExecutionOutcome:
    """Successful result of an orchestrator run."""

    status: ExecutionStatus
    final_output: str
    input_tokens: int
    output_tokens: int
    iteration_count: int
    llm_call_count: int
    tool_call_count: int


class TraceSink(Protocol):
    """Persistence boundary for ordered messages and steps."""

    async def record_message(self, message: LLMMessage) -> None:
        """Persist the next message (sequence assigned by the sink)."""
        ...

    async def record_step(self, step: StepRecord) -> None:
        """Persist the next trace step (sequence assigned by the sink)."""
        ...


@dataclass
class InMemoryTraceSink:
    """Test/demo sink that collects messages and steps in memory."""

    messages: list[LLMMessage] = field(default_factory=list)
    steps: list[StepRecord] = field(default_factory=list)

    async def record_message(self, message: LLMMessage) -> None:
        self.messages.append(message)

    async def record_step(self, step: StepRecord) -> None:
        self.steps.append(step)
