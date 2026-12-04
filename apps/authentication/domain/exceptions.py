class OtpInvalid(Exception):
    """The code is wrong, expired, already used or locked out."""


class OtpCooldownActive(Exception):
    """A code was issued too recently for this target."""

    def __init__(self, retry_after: int):
        super().__init__(f"Retry in {retry_after} seconds.")
        self.retry_after = retry_after


class RateLimited(Exception):
    """Too many requests; try again after `retry_after` seconds."""

    def __init__(self, retry_after: int):
        super().__init__(f"Rate limited. Retry in {retry_after} seconds.")
        self.retry_after = retry_after


class RateLimiterUnavailable(Exception):
    """The rate-limiting backend could not be reached; requests are refused (fail closed)."""
