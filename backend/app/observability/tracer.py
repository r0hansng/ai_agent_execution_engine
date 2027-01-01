"""Safe trace-step construction helpers.

This module is intentionally lower-level than the engine: it never imports
engine/ORM classes. It only redacts/bounds data and builds the primitive
field dict that the orchestrator maps onto its ``StepRecord``.
"""

from __future__ import annotations

import time
from typing import Any

from ..guardrails.output_sanitizer import make_preview, redact_secrets

DEFAULT_PREVIEW_CHARS = 8000


def preview(value: Any, max_chars: int = DEFAULT_PREVIEW_CHARS) -> dict[str, Any]:
    """Return a bounded, redacted JSONB-safe preview."""
    return make_preview(value, max_chars)


def elapsed_ms(start_perf: float) -> int:
    """Elapsed milliseconds since a :func:`time.perf_counter` start."""
    return max(0, int((time.perf_counter() - start_perf) * 1000))


def safe_message(message: str | None) -> str | None:
    """Redact secrets from a persisted/logged error message."""
    return redact_secrets(message) if message else message


def step_fields(
    *,
    step_type: str,
    status: str,
    tool_name: str | None = None,
    input_data: Any = None,
    output_data: Any = None,
    error_code: str | None = None,
    error_message: str | None = None,
    duration_ms: int | None = None,
    max_chars: int = DEFAULT_PREVIEW_CHARS,
) -> dict[str, Any]:
    """Build the exact keyword fields for an engine ``StepRecord``.

    Input/output are only included when supplied; everything is bounded and
    secret-redacted so the result is safe for JSONB storage and API display.
    """
    return {
        "step_type": step_type,
        "status": status,
        "tool_name": tool_name,
        "input_preview": preview(input_data, max_chars) if input_data is not None else None,
        "output_preview": preview(output_data, max_chars) if output_data is not None else None,
        "error_code": error_code,
        "error_message": safe_message(error_message),
        "duration_ms": duration_ms,
    }
