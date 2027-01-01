"""Tool metadata data access."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.tool import ToolMetadata


class ToolRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_all(self, *, only_enabled: bool = False) -> list[ToolMetadata]:
        statement = select(ToolMetadata).order_by(ToolMetadata.name.asc())
        if only_enabled:
            statement = statement.where(ToolMetadata.is_enabled.is_(True))
        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get_by_name(self, name: str) -> ToolMetadata | None:
        result = await self.session.execute(select(ToolMetadata).where(ToolMetadata.name == name))
        return result.scalar_one_or_none()

    async def get_by_names(self, names: list[str]) -> list[ToolMetadata]:
        if not names:
            return []
        result = await self.session.execute(
            select(ToolMetadata).where(ToolMetadata.name.in_(names))
        )
        return list(result.scalars().all())
