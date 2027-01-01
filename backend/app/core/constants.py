"""Static domain constants, bounds, and defaults.

The values here encode the spec's hard ranges. Runtime-configurable caps live
in :class:`app.core.config.Settings`; these constants define the absolute
contract enforced by request schemas and the engine.
"""

from __future__ import annotations

# --- Agent fields ----------------------------------------------------------
AGENT_NAME_MIN_LENGTH = 1
AGENT_NAME_MAX_LENGTH = 120
AGENT_DESCRIPTION_MAX_LENGTH = 2000
SYSTEM_PROMPT_MIN_LENGTH = 1
SYSTEM_PROMPT_MAX_LENGTH = 8000
MODEL_NAME_MAX_LENGTH = 100

DEFAULT_AGENT_MAX_ITERATIONS = 6
MIN_AGENT_ITERATIONS = 1
MAX_AGENT_ITERATIONS = 15

DEFAULT_AGENT_TIMEOUT_SECONDS = 60
MIN_AGENT_TIMEOUT_SECONDS = 5
MAX_AGENT_TIMEOUT_SECONDS = 120

MIN_TOKEN_BUDGET = 100
MAX_TOKEN_BUDGET = 50_000

MAX_ENABLED_TOOLS = 20
TOOL_NAME_MAX_LENGTH = 100

# --- Pagination ------------------------------------------------------------
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

# --- Execution statuses (string values mirrored by engine.lifecycle) ------
EXECUTION_STATUSES = (
    "queued",
    "running",
    "completed",
    "failed",
    "timed_out",
    "cancelled",
)

TERMINAL_EXECUTION_STATUSES = frozenset({"completed", "failed", "timed_out", "cancelled"})
