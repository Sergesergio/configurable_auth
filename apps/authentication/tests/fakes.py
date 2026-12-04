"""Stand-in SMS provider so tests can read the code that would have been texted."""


class RecordingSmsSender:
    messages = []

    def send(self, message):
        self.messages.append(message)


class InMemoryRateLimiter:
    """Test double with the same contract as the Redis adapter (no real time windows)."""

    counts = {}

    @classmethod
    def reset(cls):
        cls.counts.clear()

    def hit(self, key, limit, window_seconds):
        from apps.authentication.domain.results import RateLimitResult

        self.counts[key] = self.counts.get(key, 0) + 1
        allowed = self.counts[key] <= limit
        return RateLimitResult(allowed=allowed, retry_after=0 if allowed else window_seconds)


class BrokenRateLimiter:
    def hit(self, key, limit, window_seconds):
        from apps.authentication.domain.exceptions import RateLimiterUnavailable

        raise RateLimiterUnavailable("down")
