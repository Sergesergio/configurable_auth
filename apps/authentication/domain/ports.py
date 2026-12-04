from typing import Protocol

from apps.authentication.domain.results import RateLimitResult


class RateLimiter(Protocol):
    def hit(self, key: str, limit: int, window_seconds: int) -> RateLimitResult:
        """Record one request for `key`; report whether it is within `limit` per window."""
        ...
