"""Fixed-window rate limiter: Redis when configured, otherwise in-process memory."""

import time
from functools import lru_cache

import redis
from fastapi import HTTPException, Request

from app.core.config import get_settings

_memory: dict[str, tuple[int, float]] = {}


@lru_cache
def _redis() -> redis.Redis | None:
    url = get_settings().redis_url
    return redis.Redis.from_url(url, socket_timeout=1) if url else None


def _hit(key: str, window: int) -> int:
    client = _redis()
    if client is not None:
        pipe = client.pipeline()
        pipe.set(key, 0, ex=window, nx=True)
        pipe.incr(key)
        return pipe.execute()[1]
    now = time.monotonic()
    count, expires = _memory.get(key, (0, now + window))
    if now >= expires:
        count, expires = 0, now + window
    _memory[key] = (count + 1, expires)
    return count + 1


def reset_memory() -> None:
    _memory.clear()


def rate_limit(name: str, limit: int, window: int = 60):
    def dependency(request: Request) -> None:
        client = request.client.host if request.client else "unknown"
        try:
            count = _hit(f"rl:{name}:{client}", window)
        except redis.RedisError:
            raise HTTPException(503, "Service temporarily unavailable")
        if count > limit:
            raise HTTPException(
                429, "Too many requests. Try again shortly.", headers={"Retry-After": str(window)}
            )

    return dependency
