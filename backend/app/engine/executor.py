"""Coordinates the pure orchestrator with short-lived persistence sessions.

The executor never keeps a database transaction open across an LLM or tool
await. Each message/step write and each status transition uses its own
``async with session_factory()`` / ``session.begin()`` scope.
"""

from __future__ import annotations

import logging
import time
import uuid
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker

from ..core.exceptions import (
    ExecutionTimeoutError,
    MaxIterationsExceededError,
    TokenBudgetExceededError,
    ToolPermissionDeniedError,
)
from ..llm.errors import LLMProviderError
from ..models.base import utc_now
from ..models.execution import ExecutionStep
from ..models.message import ExecutionMessage
from ..observability.logging import bind_context, unbind_context
from ..repositories.execution_repo import ExecutionRepository
from ..tools.base import ToolContext
from ..tools.registry import ToolRegistry
from .lifecycle import ExecutionStatus, validate_transition
from .orchestrator import Orchestrator
from .state import AgentRunConfig, ExecutionOutcome, ExecutionState, StepRecord

logger = logging.getLogger("app.engine.executor")


class DatabaseTraceSink:
    """Persists ordered messages and steps in independent short transactions."""

    def __init__(self, session_factory: async_sessionmaker, execution_id: uuid.UUID) -> None:
        self._session_factory = session_factory
        self.execution_id = execution_id
        self._message_sequence = 0
        self._step_sequence = 0

    async def record_message(self, message) -> None:
        self._message_sequence += 1
        sequence = self._message_sequence

        tool_calls_json = None
        if message.tool_calls:
            tool_calls_json = [call.model_dump() for call in message.tool_calls]

        row = ExecutionMessage(
            execution_id=self.execution_id,
            sequence_number=sequence,
            role=message.role,
            content=message.content,
            tool_call_id=message.tool_call_id,
            tool_name=message.tool_name,
            tool_calls_json=tool_calls_json,
        )

        async with self._session_factory() as session, session.begin():
            await ExecutionRepository(session).add_message(row)

    async def record_step(self, step: StepRecord) -> None:
        self._step_sequence += 1
        sequence = self._step_sequence
        now = utc_now()

        row = ExecutionStep(
            execution_id=self.execution_id,
            sequence_number=sequence,
            step_type=step.step_type,
            tool_name=step.tool_name,
            status=step.status,
            input_preview=step.input_preview,
            output_preview=step.output_preview,
            started_at=now,
            finished_at=now,
            duration_ms=step.duration_ms,
            error_code=step.error_code,
            error_message=step.error_message,
        )

        async with self._session_factory() as session, session.begin():
            await ExecutionRepository(session).add_step(row)


class ExecutionExecutor:
    """Builds the orchestrator and durably records the terminal result."""

    def __init__(
        self,
        session_factory: async_sessionmaker,
        *,
        provider,
        registry: ToolRegistry,
        upload_dir: Path,
        max_output_chars: int,
    ) -> None:
        self._session_factory = session_factory
        self._provider = provider
        self._registry = registry
        self._upload_dir = upload_dir
        self._max_output_chars = max_output_chars

    async def run(
        self,
        *,
        execution_id: uuid.UUID,
        user_id: uuid.UUID,
        config: AgentRunConfig,
        task: str,
    ) -> None:
        bind_context(execution_id=str(execution_id), user_id=str(user_id))
        await self._mark_running(execution_id)

        sink = DatabaseTraceSink(self._session_factory, execution_id)
        tool_context = ToolContext(
            user_id=user_id,
            execution_id=execution_id,
            upload_dir=self._upload_dir,
        )
        orchestrator = Orchestrator(
            llm=self._provider,
            registry=self._registry,
            config=config,
            tool_context=tool_context,
            sink=sink,
            max_output_chars=self._max_output_chars,
        )

        started = time.monotonic()
        try:
            outcome = await orchestrator.run(task)
        except Exception as exc:
            duration_ms = int((time.monotonic() - started) * 1000)
            await self._finish_failure(execution_id, exc, duration_ms, orchestrator.state)
            unbind_context("execution_id", "user_id")
            return

        duration_ms = int((time.monotonic() - started) * 1000)
        await self._finish_success(execution_id, outcome, duration_ms)
        unbind_context("execution_id", "user_id")

    # ------------------------------------------------------------------ #
    # Status persistence
    # ------------------------------------------------------------------ #
    async def _mark_running(self, execution_id: uuid.UUID) -> None:
        async with self._session_factory() as session, session.begin():
            execution = await ExecutionRepository(session).get(execution_id)
            if execution is None:  # pragma: no cover - defensive
                raise RuntimeError(f"Execution {execution_id} vanished.")
            validate_transition(execution.status, ExecutionStatus.RUNNING)
            execution.status = ExecutionStatus.RUNNING.value
            execution.started_at = utc_now()

    async def _finish_success(
        self,
        execution_id: uuid.UUID,
        outcome: ExecutionOutcome,
        duration_ms: int,
    ) -> None:
        async with self._session_factory() as session, session.begin():
            execution = await ExecutionRepository(session).get(execution_id)
            validate_transition(execution.status, ExecutionStatus.COMPLETED)
            execution.status = ExecutionStatus.COMPLETED.value
            execution.final_output = outcome.final_output
            execution.finished_at = utc_now()
            execution.duration_ms = duration_ms
            execution.input_tokens = outcome.input_tokens or None
            execution.output_tokens = outcome.output_tokens or None
            execution.iteration_count = outcome.iteration_count
            execution.llm_call_count = outcome.llm_call_count
            execution.tool_call_count = outcome.tool_call_count

    async def _finish_failure(
        self,
        execution_id: uuid.UUID,
        exc: Exception,
        duration_ms: int,
        state: ExecutionState | None,
    ) -> None:
        status, code, message = self._classify(exc)

        async with self._session_factory() as session, session.begin():
            execution = await ExecutionRepository(session).get(execution_id)
            validate_transition(execution.status, status)
            execution.status = status.value
            execution.finished_at = utc_now()
            execution.duration_ms = duration_ms
            execution.error_code = code
            execution.error_message = message
            if state is not None:
                execution.iteration_count = state.iteration
                execution.llm_call_count = state.llm_call_count
                execution.tool_call_count = state.tool_call_count
                execution.input_tokens = state.input_tokens or None
                execution.output_tokens = state.output_tokens or None

    @staticmethod
    def _classify(exc: Exception) -> tuple[ExecutionStatus, str, str]:
        if isinstance(exc, ExecutionTimeoutError):
            return ExecutionStatus.TIMED_OUT, exc.code, exc.message
        if isinstance(
            exc,
            (
                MaxIterationsExceededError,
                TokenBudgetExceededError,
                ToolPermissionDeniedError,
                LLMProviderError,
            ),
        ):
            message = getattr(exc, "message", None) or "The execution failed."
            code = getattr(exc, "code", "EXECUTION_FAILED")
            return ExecutionStatus.FAILED, code, message

        # Unexpected error: log details server-side, store only a safe message.
        logger.exception("execution_failed_unexpectedly")
        return (
            ExecutionStatus.FAILED,
            "EXECUTION_FAILED",
            "The execution failed due to an internal error.",
        )
