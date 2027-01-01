"""Execution request/response schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..models.execution import Execution, ExecutionStep


class UsageStats(BaseModel):
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None


class ExecutionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_id: uuid.UUID
    task: str = Field(min_length=1, max_length=20_000)

    @field_validator("task")
    @classmethod
    def _task_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("task must not be empty")
        return value


class ExecutionOut(BaseModel):
    id: uuid.UUID
    agent_id: uuid.UUID | None
    agent_name_snapshot: str
    task: str
    status: str
    final_output: str | None
    started_at: datetime | None
    finished_at: datetime | None
    duration_ms: int | None
    input_tokens: int | None
    output_tokens: int | None
    iteration_count: int
    llm_call_count: int
    tool_call_count: int
    error_code: str | None
    error_message: str | None
    idempotency_key: str | None
    created_at: datetime
    usage: UsageStats


class ExecutionStepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sequence_number: int
    step_type: str
    tool_name: str | None
    status: str
    input_preview: dict[str, Any] | None
    output_preview: dict[str, Any] | None
    started_at: datetime
    finished_at: datetime | None
    duration_ms: int | None
    error_code: str | None
    error_message: str | None


def execution_to_out(execution: Execution) -> ExecutionOut:
    """Map an Execution ORM row to the API schema, computing honest usage."""
    input_tokens = execution.input_tokens
    output_tokens = execution.output_tokens
    if input_tokens is not None and output_tokens is not None:
        total_tokens: int | None = input_tokens + output_tokens
    else:
        # D-09: never fabricate totals when the provider omitted usage.
        total_tokens = None

    return ExecutionOut(
        id=execution.id,
        agent_id=execution.agent_id,
        agent_name_snapshot=execution.agent_name_snapshot,
        task=execution.task,
        status=execution.status,
        final_output=execution.final_output,
        started_at=execution.started_at,
        finished_at=execution.finished_at,
        duration_ms=execution.duration_ms,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        iteration_count=execution.iteration_count,
        llm_call_count=execution.llm_call_count,
        tool_call_count=execution.tool_call_count,
        error_code=execution.error_code,
        error_message=execution.error_message,
        idempotency_key=execution.idempotency_key,
        created_at=execution.created_at,
        usage=UsageStats(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
        ),
    )


def step_to_out(step: ExecutionStep) -> ExecutionStepOut:
    return ExecutionStepOut.model_validate(step)
