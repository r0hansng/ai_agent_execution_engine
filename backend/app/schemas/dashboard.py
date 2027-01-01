"""Dashboard summary schema (real per-user aggregates only)."""

from __future__ import annotations

from pydantic import BaseModel

from .execution import ExecutionOut


class DashboardSummary(BaseModel):
    total_executions: int
    completed_executions: int
    failed_executions: int
    timed_out_executions: int
    agent_count: int
    recent_executions: list[ExecutionOut]
