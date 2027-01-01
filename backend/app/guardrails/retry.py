"""Bounded exponential backoff with jitter and deadline awareness."""

from __future__ import annotations

import asyncio
import inspect
import random
import time
from collections.abc import Awaitable, Callable
from typing import Any

RetryablePredicate = Callable[[BaseException], bool]
RetryCallback = Callable[[BaseException, int, float], Any]


def is_retryable_error(exc: BaseException) -> bool:
    """Default predicate: honor an exception's ``retryable`` attribute."""
    return bool(getattr(exc, "retryable", False))


async def retry_async(
    operation: Callable[[], Awaitable[Any]],
    *,
    max_retries: int = 2,
    base_delay: float = 0.25,
    max_delay: float = 2.0,
    jitter: bool = True,
    deadline: float | None = None,
    is_retryable: RetryablePredicate | None = None,
    on_retry: RetryCallback | None = None,
) -> Any:
    """Run ``operation`` with bounded retries.

    Only retryable exceptions are retried; the wait is capped by the optional
    monotonic ``deadline``. ``on_retry(exc, attempt_number, delay)`` may be
    sync or async and is invoked before each backoff sleep.
    """
    predicate = is_retryable or is_retryable_error
    attempt = 0

    while True:
        try:
            return await operation()
        except Exception as exc:
            if not predicate(exc) or attempt >= max_retries:
                raise

            if deadline is not None and deadline - time.monotonic() <= 0:
                raise

            delay = min(max_delay, base_delay * (2**attempt))
            if jitter:
                delay *= 0.5 + random.random() * 0.5

            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise
                # Leave a tiny margin so the next attempt can start.
                delay = min(delay, max(0.0, remaining - 0.01))

            if on_retry is not None:
                callback_result = on_retry(exc, attempt + 1, delay)
                if inspect.isawaitable(callback_result):
                    await callback_result

            await asyncio.sleep(delay)
            attempt += 1
