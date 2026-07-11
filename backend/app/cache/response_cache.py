"""Computed-response cache.

FastF1's own cache stops us re-downloading raw data, but parsing + computing a
head-to-head comparison or a strategy fit is still expensive. This layer caches
the *final* JSON payloads keyed by a hash of the call arguments.

Two backends:
  * disk (default): one JSON file per key under the response-cache dir. Portable,
    survives restarts, works on a single mounted volume.
  * redis (optional): used when LAPLINE_REDIS_URL is set.

A per-key async lock prevents a "thundering herd" of identical cold loads (e.g.
several browser tabs requesting the same session at once).
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, TypeVar

from ..config import get_settings

logger = logging.getLogger("lapline.cache")

T = TypeVar("T")


def make_key(prefix: str, **parts: Any) -> str:
    """Build a deterministic cache key from a prefix and named parts."""
    blob = json.dumps(parts, sort_keys=True, default=str)
    digest = hashlib.sha1(blob.encode()).hexdigest()[:20]
    return f"{prefix}:{digest}"


class _DiskBackend:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        safe = key.replace(":", "__").replace("/", "_")
        return self.root / f"{safe}.json"

    def get(self, key: str) -> Any | None:
        path = self._path(key)
        if not path.exists():
            return None
        try:
            with path.open("r") as fh:
                envelope = json.load(fh)
        except (json.JSONDecodeError, OSError):
            return None
        if envelope.get("expires_at", 0) < time.time():
            path.unlink(missing_ok=True)
            return None
        return envelope.get("value")

    def set(self, key: str, value: Any, ttl: int) -> None:
        path = self._path(key)
        envelope = {"expires_at": time.time() + ttl, "value": value}
        tmp = path.with_suffix(".tmp")
        with tmp.open("w") as fh:
            json.dump(envelope, fh, default=str)
        tmp.replace(path)  # atomic on POSIX

    def clear(self) -> int:
        count = 0
        for f in self.root.glob("*.json"):
            f.unlink(missing_ok=True)
            count += 1
        return count


class _RedisBackend:
    def __init__(self, url: str) -> None:
        import redis  # imported lazily so disk-only deploys don't need redis

        self.client = redis.Redis.from_url(url, decode_responses=True)

    def get(self, key: str) -> Any | None:
        raw = self.client.get(key)
        return json.loads(raw) if raw is not None else None

    def set(self, key: str, value: Any, ttl: int) -> None:
        self.client.set(key, json.dumps(value, default=str), ex=ttl)

    def clear(self) -> int:
        keys = list(self.client.scan_iter("*"))
        if keys:
            self.client.delete(*keys)
        return len(keys)


class ResponseCache:
    def __init__(self) -> None:
        settings = get_settings()
        self.default_ttl = settings.response_cache_ttl
        if settings.redis_url:
            try:
                self._backend: _DiskBackend | _RedisBackend = _RedisBackend(settings.redis_url)
                logger.info("Response cache backend: redis")
            except Exception as exc:  # pragma: no cover - fallback path
                logger.warning("Redis unavailable (%s); falling back to disk cache", exc)
                self._backend = _DiskBackend(settings.response_cache_dir)
        else:
            self._backend = _DiskBackend(settings.response_cache_dir)
            logger.info("Response cache backend: disk (%s)", settings.response_cache_dir)
        self._locks: dict[str, asyncio.Lock] = {}
        self._locks_guard = asyncio.Lock()

    async def _lock_for(self, key: str) -> asyncio.Lock:
        async with self._locks_guard:
            lock = self._locks.get(key)
            if lock is None:
                lock = asyncio.Lock()
                self._locks[key] = lock
            return lock

    def get(self, key: str) -> Any | None:
        try:
            return self._backend.get(key)
        except Exception as exc:  # pragma: no cover - cache must never crash a request
            logger.warning("cache get failed for %s: %s", key, exc)
            return None

    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        try:
            self._backend.set(key, value, ttl or self.default_ttl)
        except Exception as exc:  # pragma: no cover
            logger.warning("cache set failed for %s: %s", key, exc)

    def clear(self) -> int:
        return self._backend.clear()

    async def get_or_compute(
        self,
        key: str,
        compute: Callable[[], Awaitable[T]],
        ttl: int | None = None,
    ) -> T:
        """Return cached value or compute it, ensuring only one concurrent
        computation per key (the others await the same result)."""
        cached = self.get(key)
        if cached is not None:
            return cached  # type: ignore[return-value]

        lock = await self._lock_for(key)
        async with lock:
            # Re-check: another waiter may have populated it while we waited.
            cached = self.get(key)
            if cached is not None:
                return cached  # type: ignore[return-value]
            value = await compute()
            self.set(key, value, ttl)
            return value


_response_cache: ResponseCache | None = None


def get_response_cache() -> ResponseCache:
    global _response_cache
    if _response_cache is None:
        _response_cache = ResponseCache()
    return _response_cache
