"""Secret redaction and bounded JSON previews for traces and tool messages."""

from __future__ import annotations

import json
import re
from typing import Any

# Common secret shapes. The actual OPENAI_API_KEY is also covered by the
# sk- pattern in practice; explicit extra secrets can be supplied too.
_SECRET_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"sk-[A-Za-z0-9_\-]{6,}"), "sk-***REDACTED***"),
    (
        re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{8,}"),
        r"\1***REDACTED***",
    ),
    (
        re.compile(r"(?i)((?:api[_-]?key|authorization)[\"']?\s*[:=]\s*[\"']?)[A-Za-z0-9._\-]{8,}"),
        r"\1***REDACTED***",
    ),
]


def redact_secrets(text: str | None, extra_secrets: list[str] | None = None) -> str:
    """Redact common credential patterns from a string."""
    if not text:
        return "" if text is None else text

    redacted = text
    for pattern, replacement in _SECRET_PATTERNS:
        redacted = pattern.sub(replacement, redacted)

    for secret in extra_secrets or []:
        if secret and len(secret) >= 8 and "replace" not in secret:
            redacted = redacted.replace(secret, "***REDACTED***")

    return redacted


def safe_json_dumps(value: Any) -> str:
    """Serialize anything to JSON without raising, then redact secrets."""
    try:
        text = json.dumps(value, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        text = str(value)
    return redact_secrets(text)


def make_preview(value: Any, max_chars: int) -> dict[str, Any]:
    """Build a bounded, redacted JSONB-safe preview for a trace step."""
    text = safe_json_dumps(value)
    truncated = len(text) > max_chars
    if truncated:
        text = text[:max_chars]
    return {"truncated": truncated, "preview": text}


def bound_tool_content(value: Any, max_chars: int) -> str:
    """Return a bounded, redacted string suitable for a tool-role message."""
    text = redact_secrets(value) if isinstance(value, str) else safe_json_dumps(value)

    if len(text) > max_chars:
        text = text[:max_chars] + "\n...[truncated by execution guardrail]"
    return text
