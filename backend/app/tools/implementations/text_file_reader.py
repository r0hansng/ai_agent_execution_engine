"""Sandboxed text-file reader.

Files are confined to ``<TOOL_UPLOAD_DIR>/<user_id>/``. The resolved path must
stay inside that per-user root, only text-like extensions are allowed, and
both file size and returned content are bounded. No writes or shell access.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from ...core.config import get_settings
from ...core.exceptions import ToolExecutionError
from ..base import BaseTool, ToolContext

settings = get_settings()

ALLOWED_EXTENSIONS = {".txt", ".md", ".csv", ".json"}


class TextFileReaderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Relative file name/path inside your private upload folder.",
    )


class TextFileReaderTool(BaseTool):
    name = "text_file_reader"
    description = (
        "Read a text-like file (.txt, .md, .csv, .json) from your private "
        "upload folder by relative filename. Path traversal and other "
        "extensions are blocked."
    )
    args_schema = TextFileReaderArgs
    timeout_seconds = 10
    retry_safe = True

    async def execute(self, arguments: TextFileReaderArgs, context: ToolContext) -> dict:
        user_root = (context.upload_dir / str(context.user_id)).resolve()
        target = (context.upload_dir / str(context.user_id) / arguments.filename).resolve()

        # 1) Containment: block absolute paths, '..' escapes, and symlink escapes.
        if target != user_root and not target.is_relative_to(user_root):
            raise ToolExecutionError(
                "Access denied: the path escapes the allowed upload directory."
            )

        # 2) Extension allowlist.
        if target.suffix.lower() not in ALLOWED_EXTENSIONS:
            allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
            raise ToolExecutionError(
                f"File type '{target.suffix or 'none'}' is not allowed. "
                f"Allowed extensions: {allowed}."
            )

        # 3) Existence / type.
        if not target.exists() or not target.is_file():
            raise ToolExecutionError("The requested file was not found.")

        # 4) Size cap.
        size_bytes = target.stat().st_size
        if size_bytes > settings.max_upload_file_bytes:
            raise ToolExecutionError(
                f"File is too large ({size_bytes} bytes); "
                f"limit is {settings.max_upload_file_bytes} bytes."
            )

        # 5) Read + decode + bound output.
        raw = target.read_bytes()
        content = raw.decode("utf-8", errors="replace")

        truncated = False
        char_limit = settings.max_tool_output_chars
        if len(content) > char_limit:
            content = content[:char_limit]
            truncated = True

        return {
            "filename": arguments.filename,
            "content": content,
            "truncated": truncated,
            "bytes_read": size_bytes,
            "encoding": "utf-8",
        }
