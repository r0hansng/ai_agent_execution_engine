"""Tool metadata ORM model.

Executable tool logic lives in ``app/tools/``; this table stores the
registry-synced metadata (name, description, JSON Schema) for the API and
agent configuration.
"""

from __future__ import annotations

from sqlalchemy import Boolean, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ToolMetadata(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A registered tool's persisted metadata."""

    __tablename__ = "tools"

    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    input_schema: Mapped[dict] = mapped_column(JSONB, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<ToolMetadata name={self.name!r} enabled={self.is_enabled}>"
