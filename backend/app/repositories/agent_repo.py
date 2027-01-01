"""Agent and agent-tool association data access.

Every read method that targets a single agent is scoped by ``user_id`` so the
service can translate a missing row into a 404 (never a 403).
"""

from __future__ import annotations

import uuid
from collections import defaultdict

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.agent import Agent, AgentTool
from ..models.tool import ToolMetadata


class AgentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, agent: Agent) -> Agent:
        self.session.add(agent)
        await self.session.flush()  # populate id + Python-side defaults
        return agent

    async def get_for_user(self, agent_id: uuid.UUID, user_id: uuid.UUID) -> Agent | None:
        result = await self.session.execute(
            select(Agent).where(Agent.id == agent_id, Agent.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def list_for_user(
        self, user_id: uuid.UUID, *, limit: int, offset: int
    ) -> tuple[list[Agent], int]:
        filters = [Agent.user_id == user_id]

        total = await self.session.scalar(select(func.count()).select_from(Agent).where(*filters))

        result = await self.session.execute(
            select(Agent)
            .where(*filters)
            .order_by(Agent.created_at.desc(), Agent.id.desc())
            .limit(limit)
            .offset(offset)
        )
        agents = list(result.scalars().all())
        return agents, int(total or 0)

    async def count_for_user(self, user_id: uuid.UUID) -> int:
        total = await self.session.scalar(
            select(func.count()).select_from(Agent).where(Agent.user_id == user_id)
        )
        return int(total or 0)

    async def delete(self, agent: Agent) -> None:
        await self.session.delete(agent)
        await self.session.flush()

    async def replace_tools(self, agent: Agent, tools: list[ToolMetadata]) -> None:
        """Replace all tool associations for an agent (caller commits)."""
        await self.session.execute(delete(AgentTool).where(AgentTool.agent_id == agent.id))
        for tool in tools:
            self.session.add(AgentTool(agent_id=agent.id, tool_id=tool.id))
        await self.session.flush()

    async def list_tool_names(self, agent_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
        """Batch-load enabled tool names for many agents (avoids N+1)."""
        if not agent_ids:
            return {}

        result = await self.session.execute(
            select(AgentTool.agent_id, ToolMetadata.name)
            .join(ToolMetadata, AgentTool.tool_id == ToolMetadata.id)
            .where(AgentTool.agent_id.in_(agent_ids))
            .order_by(ToolMetadata.name.asc())
        )

        mapping: dict[uuid.UUID, list[str]] = defaultdict(list)
        for agent_id, tool_name in result.all():
            mapping[agent_id].append(tool_name)
        return dict(mapping)
