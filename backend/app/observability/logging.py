"""Structured JSON logging with context-variable binding.

Application loggers live under the ``app`` namespace and are rendered as JSON
via structlog's :class:`ProcessorFormatter`. Uvicorn's own access/error loggers
are left untouched. Request/execution context is bound with
:func:`bind_context` and automatically merged into every record.
"""

from __future__ import annotations

import logging
import sys

import structlog

_CONFIGURED = False


def configure_logging(level: str = "INFO") -> None:
    """Configure structlog and JSON rendering for the ``app`` logger namespace."""
    global _CONFIGURED
    if _CONFIGURED:
        return

    log_level = getattr(logging, str(level).upper(), logging.INFO)

    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    structlog.configure(
        processors=[*shared_processors, structlog.processors.JSONRenderer()],
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.JSONRenderer(),
        ],
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    app_logger = logging.getLogger("app")
    app_logger.handlers = [handler]
    app_logger.propagate = False
    app_logger.setLevel(log_level)

    _CONFIGURED = True


def bind_context(**values: object) -> None:
    """Bind context values (e.g. request_id, user_id, execution_id)."""
    structlog.contextvars.bind_contextvars(**values)


def unbind_context(*keys: str) -> None:
    """Remove previously bound context keys."""
    structlog.contextvars.unbind_contextvars(*keys)


def clear_context() -> None:
    """Clear all structlog context variables for the current context."""
    structlog.contextvars.clear_contextvars()
