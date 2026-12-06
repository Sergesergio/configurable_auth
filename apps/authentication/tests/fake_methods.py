"""Stand-ins for future sign-in methods, used to prove the registry really is pluggable."""

from apps.authentication.domain.exceptions import ChallengeDeliveryFailed, ProofInvalid
from apps.authentication.domain.methods import VerifiedIdentity

PASSPHRASE = "open-sesame"


class SharedSecretEmailMethod:
    """The proof is a fixed passphrase and nothing is sent. Not a real method, just a plug-in."""

    kind = "email"
    requests = []

    def normalize(self, value):
        return value.strip().lower()

    def request(self, *, application, value, purpose):
        self.requests.append((str(application.id), value, purpose.value))

    def verify(self, *, application, value, purpose, proof):
        if proof != PASSPHRASE:
            raise ProofInvalid()
        return VerifiedIdentity(kind=self.kind, value=self.normalize(value))


class BrokenDeliveryMethod(SharedSecretEmailMethod):
    def request(self, *, application, value, purpose):
        raise ChallengeDeliveryFailed("the provider is down")
