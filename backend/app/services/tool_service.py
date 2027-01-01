"""Tool catalog reads and registry -> database metadata synchronization."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from ..core.exceptions import ResourceNotFoundError
from ..models.tool import ToolMetadata
from ..repositories.tool_repo import ToolRepository
from ..schemas.tool import ToolPublicMetadata
from ..tools.registry import ToolRegistry, get_tool_registry


class ToolService:
    def __init__(
        self,
        session: AsyncSession | None = None,
        registry: ToolRegistry | None = None,
    ) -> None:
        self.session = session
        self.registry = registry or get_tool_registry()

    # ------------------------------------------------------------------ #
    # Reads (registry is the source of truth for executable metadata)
    # ------------------------------------------------------------------ #
    def list_tools(self) -> list[ToolPublicMetadata]:
        return [self._to_public(tool) for tool in self.registry.list_tools()]

    def get_tool(self, name: str) -> ToolPublicMetadata:
        tool = self.registry.get(name)
        if tool is None:
            raise ResourceNotFoundError(f"Tool '{name}' not found.")
        return self._to_public(tool)

    @staticmethod
    def _to_public(tool) -> ToolPublicMetadata:
        return ToolPublicMetadata(
            name=tool.name,
            description=tool.description,
            input_schema=tool.parameters_schema(),
            timeout_seconds=tool.timeout_seconds,
            retry_safe=tool.retry_safe,
        )

    # ------------------------------------------------------------------ #
    # Startup metadata sync (short transaction; no external calls)
    # ------------------------------------------------------------------ #
    async def sync_registry_to_db(self) -> int:
        if self.session is None:
            raise RuntimeError("A database session is required to sync tools.")

        repo = ToolRepository(self.session)
        synced = 0
        for tool in self.registry.list_tools():
            schema = tool.parameters_schema()
            existing = await repo.get_by_name(tool.name)
            if existing is None:
                self.session.add(
                    ToolMetadata(
                        name=tool.name,
                        description=tool.description,
                        input_schema=schema,
                        is_enabled=True,
                    )
                )
            else:
                existing.description = tool.description
                existing.input_schema = schema
                existing.is_enabled = True
            synced += 1

        await self.session.commit()
        return synced
