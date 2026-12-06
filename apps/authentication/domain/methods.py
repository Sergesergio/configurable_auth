from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class VerifiedIdentity:
    """What a successful proof establishes: this person controls this identity."""

    kind: str
    value: str  # normalized


class AuthMethod(Protocol):
    """A way for someone to prove they control an identity (an email address, a phone number...).

    The sign-in flows only ever talk to this interface, so adding a method means writing one
    class and listing it in AUTH_METHODS; the flows, rate limits, audit trail, sessions and tokens
    stay exactly as they are.
    """

    kind: str  # the identity kind this method proves, for example "email"

    def normalize(self, value: str) -> str:
        """Return the canonical form of the identifier, or raise InvalidIdentityValue."""
        ...

    def request(self, *, application, value: str, purpose) -> None:
        """Start a challenge (for example send a code). May raise ChallengeDeliveryFailed."""
        ...

    def verify(self, *, application, value: str, purpose, proof: str) -> VerifiedIdentity:
        """Check the proof (the code the person typed, a token...). Raise ProofInvalid if wrong."""
        ...
