"""Tool contract: context, result convention, and the abstract base class.

A tool receives ONLY a :class:`ToolContext` (user/execution ids + an upload
root) and validated arguments. It never receives a database session, an HTTP
request, or raw environment configuration.
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar

from pydantic import BaseModel


@dataclass(frozen=True)
class ToolContext:
    """Read-only per-execution context passed to every tool."""

    user_id: uuid.UUID
    execution_id: uuid.UUID
    upload_dir: Path


class BaseTool(ABC):
    """Abstract tool. Subclasses set class metadata and implement ``execute``."""

    #: Unique snake_case tool name (matches ``^[a-z][a-z0-9_]*$``).
    name: ClassVar[str] = ""
    description: ClassVar[str] = ""
    #: Pydantic model used to validate arguments; must forbid extra fields.
    args_schema: ClassVar[type[BaseModel]]
    #: Per-call timeout in seconds (also capped by the execution deadline).
    timeout_seconds: ClassVar[int] = 10
    #: Whether retrying this tool on a transient failure is safe.
    retry_safe: ClassVar[bool] = False

    @abstractmethod
    async def execute(self, arguments: BaseModel, context: ToolContext) -> dict[str, Any]:
        """Run the tool and return a JSON-serializable result dict."""
        raise NotImplementedError

    # ------------------------------------------------------------------ #
    # Schema export
    # ------------------------------------------------------------------ #
    def parameters_schema(self) -> dict[str, Any]:
        """Return the JSON Schema for this tool's arguments."""
        return self.args_schema.model_json_schema()

    def function_schema(self) -> dict[str, Any]:
        """Return the OpenAI function-calling schema wrapper."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters_schema(),
            },
        }
