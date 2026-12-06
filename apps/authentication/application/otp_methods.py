from apps.authentication.application.otp import DELIVERY_ERRORS, create_and_send_otp, verify_otp
from apps.authentication.domain.exceptions import ChallengeDeliveryFailed
from apps.authentication.domain.methods import VerifiedIdentity
from apps.identities.public import normalize_identity_value


class OtpMethod:
    """One-time codes sent to an email or phone. The two plug-ins differ only in kind."""

    kind = ""

    def normalize(self, value: str) -> str:
        return normalize_identity_value(self.kind, value)[1]

    def request(self, *, application, value: str, purpose) -> None:
        try:
            create_and_send_otp(
                application=application, kind=self.kind, value=value, purpose=purpose
            )
        except DELIVERY_ERRORS as exc:
            raise ChallengeDeliveryFailed("Could not deliver the code.") from exc

    def verify(self, *, application, value: str, purpose, proof: str) -> VerifiedIdentity:
        verified = verify_otp(
            application_id=application.id,
            kind=self.kind,
            value=value,
            purpose=purpose,
            code=proof,
        )
        return VerifiedIdentity(kind=verified.kind, value=verified.value)


class EmailOtpMethod(OtpMethod):
    kind = "email"


class PhoneOtpMethod(OtpMethod):
    kind = "phone"
