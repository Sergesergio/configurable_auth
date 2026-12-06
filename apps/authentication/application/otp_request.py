import logging

from apps.applications.public import ApplicationNotFound, get_active_application
from apps.audit.public import AuditEvents, record_event
from apps.authentication.application.methods import get_method
from apps.authentication.application.rate_limiting import enforce_otp_request_limits
from apps.authentication.domain.exceptions import ChallengeDeliveryFailed, UnknownMethod
from apps.authentication.domain.models import OtpChallenge
from apps.identities.public import identity_exists

logger = logging.getLogger(__name__)

REQUESTABLE_PURPOSES = (
    OtpChallenge.Purpose.REGISTRATION,
    OtpChallenge.Purpose.LOGIN,
    OtpChallenge.Purpose.LINK_IDENTITY,
)
# These purposes add a NEW identity, so a challenge is only worth starting if it does not exist yet.
NEW_IDENTITY_PURPOSES = (OtpChallenge.Purpose.REGISTRATION, OtpChallenge.Purpose.LINK_IDENTITY)


def request_otp(*, application_id, kind: str, value: str, purpose, client_ip: str) -> None:
    """Accept a request for a challenge. Every limit is applied here, the same way on every path.

    Whether a challenge is actually started is decided later, in a background task, so the
    caller cannot tell from the response (or from its speed) whether the identity exists.
    """
    purpose = OtpChallenge.Purpose(purpose)
    if purpose not in REQUESTABLE_PURPOSES:
        raise ValueError(
            "Only registration and login codes can be requested this way, "
            "plus link-identity codes for signed-in users."
        )
    application = get_active_application(application_id)
    method = get_method(kind)
    kind, value = method.kind, method.normalize(value)
    enforce_otp_request_limits(
        application_id=application.id,
        kind=kind,
        value=value,
        purpose=purpose.value,
        client_ip=client_ip,
    )
    record_event(
        AuditEvents.OTP_REQUESTED,
        application_id=application.id,
        target_kind=kind,
        target_value=value,
        ip_address=client_ip,
        metadata={"purpose": purpose.value},
    )
    from apps.authentication.tasks import deliver_requested_otp_task

    deliver_requested_otp_task.delay(str(application.id), kind, value, purpose.value)


def deliver_requested_otp(*, application_id, kind: str, value: str, purpose: str) -> None:
    """Start a challenge only if it makes sense: add a new identity or log in an existing one."""
    purpose = OtpChallenge.Purpose(purpose)
    try:
        application = get_active_application(application_id)
    except ApplicationNotFound:
        return
    exists = identity_exists(application_id=application.id, kind=kind, value=value)
    if (purpose in NEW_IDENTITY_PURPOSES and exists) or (
        purpose == OtpChallenge.Purpose.LOGIN and not exists
    ):
        return
    try:
        get_method(kind).request(application=application, value=value, purpose=purpose)
    except UnknownMethod:
        logger.warning("Sign-in method %r is no longer enabled.", kind)
    except ChallengeDeliveryFailed:
        # Never log the target.
        logger.warning("Challenge delivery failed (kind=%s, purpose=%s).", kind, purpose.value)
