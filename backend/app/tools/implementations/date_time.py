"""Current date/time tool with validated IANA timezone support."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, field_validator

from ...core.exceptions import ToolExecutionError
from ..base import BaseTool, ToolContext


class DateTimeArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timezone: str = "UTC"

    @field_validator("timezone")
    @classmethod
    def _valid_timezone(cls, value: str) -> str:
        value = (value or "UTC").strip() or "UTC"
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Unknown IANA timezone '{value}'.") from exc
        return value


class DateTimeTool(BaseTool):
    name = "date_time"
    description = (
        "Get the current date and time. Optionally pass an IANA timezone name "
        "(for example 'UTC', 'America/New_York', 'Asia/Kolkata')."
    )
    args_schema = DateTimeArgs
    timeout_seconds = 5
    retry_safe = True

    async def execute(self, arguments: DateTimeArgs, context: ToolContext) -> dict:
        try:
            tz = ZoneInfo(arguments.timezone)
        except ZoneInfoNotFoundError as exc:  # defensive; schema already validates
            raise ToolExecutionError(f"Unknown timezone '{arguments.timezone}'.") from exc

        now = datetime.now(tz)
        return {
            "timezone": arguments.timezone,
            "iso_timestamp": now.isoformat(),
            "date": now.date().isoformat(),
            "time": now.time().replace(microsecond=0).isoformat(),
            "unix_timestamp": int(now.timestamp()),
        }
