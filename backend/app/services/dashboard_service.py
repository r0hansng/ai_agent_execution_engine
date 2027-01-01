"""Dashboard aggregate service."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from ..repositories.agent_repo import AgentRepository
from ..repositories.execution_repo import ExecutionRepository
from ..schemas.dashboard import DashboardSummary
from ..schemas.execution import execution_to_out

_RECENT_LIMIT = 5


class DashboardService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.executions = ExecutionRepository(session)
        self.agents = AgentRepository(session)

    async def summary(self, user_id: uuid.UUID) -> DashboardSummary:
        counts = await self.executions.status_counts(user_id)
        total = sum(counts.values())
        agent_count = await self.agents.count_for_user(user_id)
        recent_rows, _ = await self.executions.list_for_user(user_id, limit=_RECENT_LIMIT, offset=0)

        return DashboardSummary(
            total_executions=total,
            completed_executions=counts.get("completed", 0),
            failed_executions=counts.get("failed", 0),
            timed_out_executions=counts.get("timed_out", 0),
            agent_count=agent_count,
            recent_executions=[execution_to_out(row) for row in recent_rows],
        )
