"""Tool metadata response schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ToolPublicMetadata(BaseModel):
    name: str
    description: str
    input_schema: dict[str, Any]
    timeout_seconds: int
    retry_safe: bool
