from functools import lru_cache

import redis
from django.conf import settings

from apps.authentication.domain.exceptions import RateLimiterUnavailable
from apps.authentication.domain.results import RateLimitResult


@lru_cache(maxsize=1)
def _default_client(url: str):
    return redis.Redis.from_url(
        url, socket_connect_timeout=1, socket_timeout=1, decode_responses=True
    )


class RedisRateLimiter:
    """Fixed-window counter in Redis. Fails closed when Redis cannot be reached."""

    def __init__(self, client=None, prefix: str = ""):
        self._client = client if client is not None else _default_client(settings.REDIS_URL)
        self._prefix = prefix

    def hit(self, key: str, limit: int, window_seconds: int) -> RateLimitResult:
        full_key = f"{self._prefix}{key}"
        try:
            pipe = self._client.pipeline(transaction=True)
            pipe.set(full_key, 0, ex=window_seconds, nx=True)
            pipe.incr(full_key)
            pipe.ttl(full_key)
            _, count, ttl = pipe.execute()
            if ttl < 0:  # defensive: a counter must never live without an expiry
                self._client.expire(full_key, window_seconds)
                ttl = window_seconds
        except redis.RedisError as exc:
            raise RateLimiterUnavailable("Rate limiter backend is unavailable.") from exc
        allowed = count <= limit
        return RateLimitResult(allowed=allowed, retry_after=0 if allowed else max(1, ttl))
