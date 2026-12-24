"""Bounded thread-safe sliding-window rate limiter."""

import threading
import time
from collections import deque

_MAX_KEYS = 4096
_LOCK = threading.Lock()
_BUCKETS: dict[tuple[str, str], deque[float]] = {}


def allow_request(
    bucket: str,
    client_key: str,
    limit: int,
    window_seconds: float = 60.0,
    *,
    now: float | None = None,
) -> bool:
    """Record a request and return whether it is within the rate limit.

    Args:
        bucket: Logical endpoint group name.
        client_key: Client IP or identifier.
        limit: Maximum requests allowed in ``window_seconds``.
        window_seconds: Sliding window duration in seconds.
        now: Optional monotonic timestamp override for tests.

    Returns:
        True if allowed, False if the rate limit is exceeded.
    """
    moment = time.monotonic() if now is None else now
    cutoff = moment - window_seconds
    key = (bucket, client_key or "unknown")
    with _LOCK:
        if key not in _BUCKETS and len(_BUCKETS) >= _MAX_KEYS:
            _evict_oldest()
        # The key goes to the end, so the first one is the one that was quiet longest.
        stamps = _BUCKETS[key] = _BUCKETS.pop(key, deque())
        while stamps and stamps[0] <= cutoff:
            stamps.popleft()
        if len(stamps) >= limit:
            return False
        stamps.append(moment)
        return True


def is_limited(
    bucket: str,
    client_key: str,
    limit: int,
    window_seconds: float = 60.0,
    *,
    now: float | None = None,
) -> bool:
    """Return whether a client has used up its requests, without recording one.

    Args:
        bucket: Logical endpoint group name.
        client_key: Client IP or identifier.
        limit: Maximum requests allowed in ``window_seconds``.
        window_seconds: Sliding window duration in seconds.
        now: Optional monotonic timestamp override for tests.

    Returns:
        True when ``limit`` requests were recorded in the window.
    """
    cutoff = (time.monotonic() if now is None else now) - window_seconds
    with _LOCK:
        stamps = _BUCKETS.get((bucket, client_key or "unknown"), deque())
        return sum(1 for stamp in stamps if stamp > cutoff) >= limit


def _evict_oldest() -> None:
    """Drop the key that was quiet longest when the bucket table reaches ``_MAX_KEYS``."""
    oldest = next(iter(_BUCKETS), None)
    if oldest is not None:
        _BUCKETS.pop(oldest, None)


def reset_limits() -> None:
    """Clear all recorded rate-limit buckets."""
    with _LOCK:
        _BUCKETS.clear()
