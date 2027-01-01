"""Execution orchestration: create (idempotent), run synchronously, query/delete."""

from __future__ import annotations

import math
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ..core.config import Settings, get_settings
from ..core.exceptions import (
    AgentDisabledError,
    ConflictError,
    ResourceNotFoundError,
)
from ..engine.executor import ExecutionExecutor
from ..engine.lifecycle import ExecutionStatus
from ..engine.state import AgentRunConfig
from ..llm.base import BaseLLMProvider
from ..models.execution import Execution
from ..repositories.agent_repo import AgentRepository
from ..repositories.execution_repo import ExecutionRepository
from ..schemas.common import PageMeta, PaginatedResponse
from ..schemas.execution import (
    ExecutionCreate,
    ExecutionOut,
    ExecutionStepOut,
    execution_to_out,
    step_to_out,
)
from ..tools.registry import ToolRegistry, get_tool_registry

settings: Settings = get_settings()


class ExecutionService:
    def __init__(
        self,
        session: AsyncSession,
        provider: BaseLLMProvider | None,
        session_factory: async_sessionmaker,
        registry: ToolRegistry | None = None,
    ) -> None:
        self.session = session
        self.provider = provider
        self.session_factory = session_factory
        self.registry = registry or get_tool_registry()
        self.executions = ExecutionRepository(session)
        self.agents = AgentRepository(session)

    # ------------------------------------------------------------------ #
    # Create + run
    # ------------------------------------------------------------------ #
    async def create_and_run(
        self,
        user_id: uuid.UUID,
        payload: ExecutionCreate,
        idempotency_key: str | None,
    ) -> ExecutionOut:
        # D-13: replay an existing execution for the same idempotency key.
        if idempotency_key:
            existing = await self.executions.get_by_idempotency_key(user_id, idempotency_key)
            if existing is not None:
                return execution_to_out(existing)

        agent = await self.agents.get_for_user(payload.agent_id, user_id)
        if agent is None:
            raise ResourceNotFoundError("Agent not found.")
        if not agent.is_enabled:
            raise AgentDisabledError("The agent is disabled and cannot be executed.")

        names_map = await self.agents.list_tool_names([agent.id])
        enabled_tools = names_map.get(agent.id, [])

        execution = Execution(
            user_id=user_id,
            agent_id=agent.id,
            agent_name_snapshot=agent.name,
            task=payload.task,
            status=ExecutionStatus.QUEUED.value,
            idempotency_key=idempotency_key,
        )

        try:
            await self.executions.add(execution)
            await self.session.commit()
        except IntegrityError:
            # Concurrent request with the same (user, idempotency_key).
            await self.session.rollback()
            if idempotency_key:
                existing = await self.executions.get_by_idempotency_key(user_id, idempotency_key)
                if existing is not None:
                    return execution_to_out(existing)
            raise ConflictError("An execution with this idempotency key already exists.") from None

        config = AgentRunConfig(
            agent_id=agent.id,
            name=agent.name,
            system_prompt=agent.system_prompt,
            model=agent.model,
            max_iterations=agent.max_iterations,
            timeout_seconds=agent.timeout_seconds,
            token_budget=agent.token_budget,
            enabled_tools=enabled_tools,
        )

        executor = ExecutionExecutor(
            self.session_factory,
            provider=self.provider,
            registry=self.registry,
            upload_dir=settings.upload_dir_resolved,
            max_output_chars=settings.max_tool_output_chars,
        )
        await executor.run(
            execution_id=execution.id,
            user_id=user_id,
            config=config,
            task=payload.task,
        )

        # The executor wrote through independent short sessions. Read the final
        # row in a fresh short session rather than reusing the request session
        # that was idle across the LLM/tool awaits.
        async with self.session_factory() as read_session:
            final = await ExecutionRepository(read_session).get(
                execution.id, user_id
            )
        if final is None:  # pragma: no cover - defensive
            raise ResourceNotFoundError("Execution not found after run.")
        return execution_to_out(final)

    # ------------------------------------------------------------------ #
    # Reads
    # ------------------------------------------------------------------ #
    async def list(
        self,
        user_id: uuid.UUID,
        *,
        page: int,
        page_size: int,
        status: str | None,
        agent_id: uuid.UUID | None,
    ) -> PaginatedResponse[ExecutionOut]:
        offset = (page - 1) * page_size
        rows, total = await self.executions.list_for_user(
            user_id,
            limit=page_size,
            offset=offset,
            status=status,
            agent_id=agent_id,
        )
        items = [execution_to_out(row) for row in rows]
        total_pages = math.ceil(total / page_size) if total else 0
        return PaginatedResponse[ExecutionOut](
            items=items,
            meta=PageMeta(
                page=page,
                page_size=page_size,
                total=total,
                total_pages=total_pages,
            ),
        )

    async def get_detail(self, user_id: uuid.UUID, execution_id: uuid.UUID) -> ExecutionOut:
        execution = await self._get_owned_or_404(user_id, execution_id)
        return execution_to_out(execution)

    async def list_steps(
        self, user_id: uuid.UUID, execution_id: uuid.UUID
    ) -> list[ExecutionStepOut]:
        await self._get_owned_or_404(user_id, execution_id)
        steps = await self.executions.list_steps(execution_id)
        return [step_to_out(step) for step in steps]

    async def delete(self, user_id: uuid.UUID, execution_id: uuid.UUID) -> None:
        execution = await self._get_owned_or_404(user_id, execution_id)
        await self.executions.delete(execution)
        await self.session.commit()

    async def _get_owned_or_404(self, user_id: uuid.UUID, execution_id: uuid.UUID) -> Execution:
        execution = await self.executions.get(execution_id, user_id)
        if execution is None:
            raise ResourceNotFoundError("Execution not found.")
        return execution
