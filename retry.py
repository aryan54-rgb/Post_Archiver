"""
retry.py
--------
A small, dependency-free retry decorator for transient failures
(e.g. a selector not yet rendered, a brief network hiccup).
"""

import logging
import time
from functools import wraps
from typing import Callable, Type, Tuple

logger = logging.getLogger(__name__)


def retry(
    max_attempts: int = 3,
    backoff_seconds: float = 2.0,
    exceptions: Tuple[Type[BaseException], ...] = (Exception,),
):
    """Retries a function call on the given exception types, with linear
    backoff. Re-raises the last exception if all attempts fail.

    Args:
        max_attempts: total number of attempts (including the first).
        backoff_seconds: base delay between attempts; multiplied by the
            attempt number for simple linear backoff.
        exceptions: exception types that should trigger a retry.
    """

    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exc = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:  # noqa: BLE001
                    last_exc = exc
                    logger.warning(
                        "Attempt %d/%d failed for %s: %s",
                        attempt, max_attempts, func.__name__, exc,
                    )
                    if attempt < max_attempts:
                        time.sleep(backoff_seconds * attempt)
            logger.error("All %d attempts failed for %s.", max_attempts, func.__name__)
            raise last_exc

        return wrapper

    return decorator
