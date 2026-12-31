"""Small in-memory sliding-window limiter.

Limitation: counts are per process and reset on restart. Use Redis if the API
ever runs with more than one worker.
"""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, status


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        hits = self._hits[key]
        while hits and now - hits[0] > window_seconds:
            hits.popleft()
        if len(hits) >= limit:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts")
        hits.append(now)

    def reset(self) -> None:
        self._hits.clear()


auth_limiter = RateLimiter()
