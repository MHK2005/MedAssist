"""Small in-memory rate limiter.

Counts requests per client address in a sliding window. It lives in one
process, which is right for a single server; behind several workers each
keeps its own count, and a shared store (Redis) would replace this module.
"""

from __future__ import annotations

import os
import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import HTTPException, Request, status

from app.core.config import get_settings

_hits: dict[str, deque[float]] = defaultdict(deque)


def reset() -> None:
    _hits.clear()


def client_address(request: Request) -> str:
    """The caller's address. On Vercel the connection comes from its proxy, which
    overwrites X-Forwarded-For with the real client, so the header can be trusted there."""
    if os.environ.get("VERCEL"):
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if forwarded:
            return forwarded
    return request.client.host if request.client else "unknown"


def rate_limit(name: str, limit: int, window_seconds: int) -> Callable[[Request], None]:
    def check(request: Request) -> None:
        if not get_settings().RATE_LIMIT_ENABLED:
            return
        client = client_address(request)
        key = f"{name}:{client}"
        now = time.monotonic()
        hits = _hits[key]
        while hits and now - hits[0] > window_seconds:
            hits.popleft()
        if len(hits) >= limit:
            retry = max(1, int(window_seconds - (now - hits[0])))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many attempts. Try again in {retry} seconds.",
                headers={"Retry-After": str(retry)},
            )
        hits.append(now)

    return check
