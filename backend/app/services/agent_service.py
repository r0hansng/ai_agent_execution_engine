"""Agent configuration business logic, ownership scoped to a user."""

from __future__ import annotations

import math
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from ..core.config import get_settings
from ..core.exceptions import DomainValidationError, ResourceNotFoundError
from ..models.agent import Agent
from ..models.tool import ToolMetadata
from ..repositories.agent_repo import AgentRepository
from ..repositories.tool_repo import ToolRepository
from ..schemas.agent import AgentCreate, AgentOut, AgentUpdate
from ..schemas.common import PageMeta, PaginatedResponse

settings = get_settings()


class AgentService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.agents = AgentRepository(session)
        self.tools = ToolRepository(session)

    # ------------------------------------------------------------------ #
    # Commands
    # ------------------------------------------------------------------ #
    async def create(self, user_id: uuid.UUID, data: AgentCreate) -> AgentOut:
        self._validate_model(data.model)
        tools = await self._resolve_tools(data.enabled_tools)

        agent = Agent(
            user_id=user_id,
            name=data.name,
            description=data.description,
            system_prompt=data.system_prompt,
            model=data.model,
            max_iterations=data.max_iterations,
            timeout_seconds=data.timeout_seconds,
            token_budget=data.token_budget,
            is_enabled=data.is_enabled,
        )
        await self.agents.add(agent)
        await self.agents.replace_tools(agent, tools)

        await self.session.commit()
        await self.session.refresh(agent)
        return await self._to_out(agent)

    async def update(self, user_id: uuid.UUID, agent_id: uuid.UUID, data: AgentUpdate) -> AgentOut:
        agent = await self._get_owned_or_404(agent_id, user_id)
        changes = data.model_dump(exclude_unset=True)

        if "model" in changes and changes["model"] is not None:
            self._validate_model(changes["model"])

        enabled_tools = changes.pop("enabled_tools", _UNSET)

        for field_name, value in changes.items():
            setattr(agent, field_name, value)

        if enabled_tools is not _UNSET:
            requested = enabled_tools or []
            tools = await self._resolve_tools(requested)
            await self.agents.replace_tools(agent, tools)

        await self.session.commit()
        await self.session.refresh(agent)
        return await self._to_out(agent)

    async def delete(self, user_id: uuid.UUID, agent_id: uuid.UUID) -> None:
        agent = await self._get_owned_or_404(agent_id, user_id)
        await self.agents.delete(agent)
        await self.session.commit()

    # ------------------------------------------------------------------ #
    # Queries
    # ------------------------------------------------------------------ #
    async def list(
        self, user_id: uuid.UUID, *, page: int, page_size: int
    ) -> PaginatedResponse[AgentOut]:
        offset = (page - 1) * page_size
        agents, total = await self.agents.list_for_user(user_id, limit=page_size, offset=offset)
        names_map = await self.agents.list_tool_names([agent.id for agent in agents])
        items = [self._build_out(agent, names_map.get(agent.id, [])) for agent in agents]
        total_pages = math.ceil(total / page_size) if total else 0
        return PaginatedResponse[AgentOut](
            items=items,
            meta=PageMeta(
                page=page,
                page_size=page_size,
                total=total,
                total_pages=total_pages,
            ),
        )

    async def get(self, user_id: uuid.UUID, agent_id: uuid.UUID) -> AgentOut:
        agent = await self._get_owned_or_404(agent_id, user_id)
        return await self._to_out(agent)

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    async def _get_owned_or_404(self, agent_id: uuid.UUID, user_id: uuid.UUID) -> Agent:
        agent = await self.agents.get_for_user(agent_id, user_id)
        if agent is None:
            # Deliberately identical for missing and cross-user resources.
            raise ResourceNotFoundError("Agent not found.")
        return agent

    @staticmethod
    def _validate_model(model: str) -> None:
        if model not in settings.allowed_models:
            allowed = ", ".join(settings.allowed_models)
            raise DomainValidationError(
                f"Model '{model}' is not in the allowed model list ({allowed})."
            )

    async def _resolve_tools(self, names: list[str]) -> list[ToolMetadata]:
        if not names:
            return []
        tools = await self.tools.get_by_names(names)
        by_name = {tool.name: tool for tool in tools if tool.is_enabled}
        unavailable = [name for name in names if name not in by_name]
        if unavailable:
            raise DomainValidationError(
                "Unknown or disabled tool(s): " + ", ".join(unavailable) + "."
            )
        # Return in the requested order (schema already de-duplicated).
        return [by_name[name] for name in names]

    async def _to_out(self, agent: Agent) -> AgentOut:
        names_map = await self.agents.list_tool_names([agent.id])
        return self._build_out(agent, names_map.get(agent.id, []))

    @staticmethod
    def _build_out(agent: Agent, tool_names: list[str]) -> AgentOut:
        return AgentOut(
            id=agent.id,
            name=agent.name,
            description=agent.description,
            system_prompt=agent.system_prompt,
            model=agent.model,
            max_iterations=agent.max_iterations,
            timeout_seconds=agent.timeout_seconds,
            token_budget=agent.token_budget,
            is_enabled=agent.is_enabled,
            enabled_tools=sorted(tool_names),
            created_at=agent.created_at,
            updated_at=agent.updated_at,
        )


# Sentinel for "field was not provided" in a partial update.
_UNSET = object()
