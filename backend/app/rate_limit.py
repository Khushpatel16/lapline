"""Small in-process sliding-window limiter for sensitive and expensive routes.

This protects a single portfolio deployment without another dependency. At
multi-replica scale the same interface can move to Redis.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

_events: dict[str, deque[float]] = defaultdict(deque)
_lock = threading.Lock()


def enforce_rate_limit(
    request: Request,
    *,
    bucket: str,
    limit: int,
    window_seconds: int,
) -> None:
    forwarded = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
    client = forwarded or (request.client.host if request.client else "unknown")
    key = f"{bucket}:{client}"
    now = time.monotonic()
    cutoff = now - window_seconds
    with _lock:
        queue = _events[key]
        while queue and queue[0] <= cutoff:
            queue.popleft()
        if len(queue) >= limit:
            retry_after = max(1, int(window_seconds - (now - queue[0])))
            raise HTTPException(
                status_code=429,
                detail="Too many requests. Try again shortly.",
                headers={"Retry-After": str(retry_after)},
            )
        queue.append(now)

        # Opportunistic cleanup keeps long-running processes bounded.
        if len(_events) > 5000:
            stale = [
                item_key
                for item_key, values in _events.items()
                if not values or values[-1] <= cutoff
            ]
            for item_key in stale[:1000]:
                _events.pop(item_key, None)
