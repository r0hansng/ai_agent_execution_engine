"""Execution / step / message data access.

Methods only issue queries and stage ORM work. Transaction boundaries are
owned by callers: the request-scoped session commits in services, while the
trace sink and terminal updates use tiny ``async with session.begin()`` blocks.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.execution import Execution, ExecutionStep
from ..models.message import ExecutionMessage


class ExecutionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ------------------------------------------------------------------ #
    # Execution
    # ------------------------------------------------------------------ #
    async def add(self, execution: Execution) -> Execution:
        self.session.add(execution)
        await self.session.flush()
        return execution

    async def get(
        self, execution_id: uuid.UUID, user_id: uuid.UUID | None = None
    ) -> Execution | None:
        statement = select(Execution).where(Execution.id == execution_id)
        if user_id is not None:
            statement = statement.where(Execution.user_id == user_id)
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_by_idempotency_key(
        self, user_id: uuid.UUID, idempotency_key: str
    ) -> Execution | None:
        result = await self.session.execute(
            select(Execution).where(
                Execution.user_id == user_id,
                Execution.idempotency_key == idempotency_key,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        user_id: uuid.UUID,
        *,
        limit: int,
        offset: int,
        status: str | None = None,
        agent_id: uuid.UUID | None = None,
    ) -> tuple[list[Execution], int]:
        filters = [Execution.user_id == user_id]
        if status:
            filters.append(Execution.status == status)
        if agent_id is not None:
            filters.append(Execution.agent_id == agent_id)

        total = await self.session.scalar(
            select(func.count()).select_from(Execution).where(*filters)
        )

        result = await self.session.execute(
            select(Execution)
            .where(*filters)
            .order_by(Execution.created_at.desc(), Execution.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all()), int(total or 0)

    async def status_counts(self, user_id: uuid.UUID) -> dict[str, int]:
        """Return ``{status: count}`` for one user's executions."""
        result = await self.session.execute(
            select(Execution.status, func.count())
            .where(Execution.user_id == user_id)
            .group_by(Execution.status)
        )
        return {status: int(count) for status, count in result.all()}

    async def delete(self, execution: Execution) -> None:
        await self.session.delete(execution)
        await self.session.flush()

    # ------------------------------------------------------------------ #
    # Steps
    # ------------------------------------------------------------------ #
    async def add_step(self, step: ExecutionStep) -> ExecutionStep:
        self.session.add(step)
        await self.session.flush()
        return step

    async def list_steps(self, execution_id: uuid.UUID) -> Sequence[ExecutionStep]:
        result = await self.session.execute(
            select(ExecutionStep)
            .where(ExecutionStep.execution_id == execution_id)
            .order_by(
                ExecutionStep.sequence_number.asc(),
                ExecutionStep.started_at.asc(),
            )
        )
        return result.scalars().all()

    # ------------------------------------------------------------------ #
    # Messages
    # ------------------------------------------------------------------ #
    async def add_message(self, message: ExecutionMessage) -> ExecutionMessage:
        self.session.add(message)
        await self.session.flush()
        return message
