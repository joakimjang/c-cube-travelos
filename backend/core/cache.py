"""Cache abstraction (Section 30 item 16).

Redis when `CCUBE_REDIS_URL` is set; otherwise an in-process TTL dict so the
foundation runs with zero infra. Same async interface either way.
"""

from __future__ import annotations

import time
from typing import Protocol

from backend.core.config import settings
from backend.core.logging import get_logger

log = get_logger("cache")


class Cache(Protocol):
    async def get(self, key: str) -> str | None: ...
    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None: ...
    async def delete(self, key: str) -> None: ...
    async def close(self) -> None: ...


class InMemoryCache:
    def __init__(self) -> None:
        self._store: dict[str, tuple[str, float | None]] = {}

    async def get(self, key: str) -> str | None:
        item = self._store.get(key)
        if item is None:
            return None
        value, expires_at = item
        if expires_at is not None and expires_at < time.monotonic():
            self._store.pop(key, None)
            return None
        return value

    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        expires_at = time.monotonic() + ttl_seconds if ttl_seconds else None
        self._store[key] = (value, expires_at)

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)

    async def close(self) -> None:
        self._store.clear()


class RedisCache:
    def __init__(self, url: str) -> None:
        import redis.asyncio as aioredis

        self._client = aioredis.from_url(url, decode_responses=True)

    async def get(self, key: str) -> str | None:
        value = await self._client.get(key)
        return value if value is None else str(value)

    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        await self._client.set(key, value, ex=ttl_seconds)

    async def delete(self, key: str) -> None:
        await self._client.delete(key)

    async def close(self) -> None:
        await self._client.aclose()


_cache: Cache | None = None


def get_cache() -> Cache:
    global _cache
    if _cache is None:
        if settings.redis_url:
            log.info("cache_backend", backend="redis")
            _cache = RedisCache(settings.redis_url)
        else:
            log.info("cache_backend", backend="in_memory")
            _cache = InMemoryCache()
    return _cache


async def reset_cache() -> None:
    global _cache
    if _cache is not None:
        await _cache.close()
    _cache = None
