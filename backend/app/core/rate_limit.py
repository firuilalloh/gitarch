"""Thread-safe sliding-window in-memory rate limiter returning HTTP 429 with Retry-After."""

from __future__ import annotations

import math
import threading
import time
from collections import deque

from fastapi import HTTPException, Request, status


class SlidingWindowRateLimiter:
    """Bounded in-memory rate limiter keyed by bucket + client identifier."""

    def __init__(self, max_buckets: int = 4096) -> None:
        self._lock = threading.Lock()
        self._max_buckets = max_buckets
        self._hits: dict[str, deque[float]] = {}

    def check(self, key: str, *, limit: int, window_seconds: int, message: str) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            if len(self._hits) >= self._max_buckets and key not in self._hits:
                # Evict stale buckets first
                stale = [k for k, dq in self._hits.items() if not dq or dq[-1] < cutoff]
                for k in stale[:256]:
                    self._hits.pop(k, None)
                if len(self._hits) >= self._max_buckets:
                    self._hits.pop(next(iter(self._hits)), None)

            dq = self._hits.setdefault(key, deque())
            while dq and dq[0] <= cutoff:
                dq.popleft()

            if len(dq) >= limit:
                retry_after = max(1, math.ceil(window_seconds - (now - dq[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"{message} Coba lagi dalam {retry_after} detik.",
                    headers={"Retry-After": str(retry_after)},
                )

            dq.append(now)

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()


def client_ip_from_request(request: Request | None) -> str:
    """Extract client IP safely (supports reverse proxies like Render/Vercel)."""
    if request is None:
        return "local"
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    if request.client and request.client.host:
        return request.client.host
    return "unknown"
