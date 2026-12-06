class ProofInvalid(Exception):
    """The proof of ownership (a code, a token, ...) is wrong, expired, used or locked out."""


class OtpInvalid(ProofInvalid):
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


class UnknownMethod(Exception):
    """No enabled sign-in method handles this kind of identity."""


class ChallengeDeliveryFailed(Exception):
    """A method could not deliver its challenge (for example the email or SMS provider is down)."""
