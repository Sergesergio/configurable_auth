import logging

from apps.applications.public import ApplicationNotFound, get_active_application
from apps.authentication.application.otp import DELIVERY_ERRORS, create_and_send_otp
from apps.authentication.application.rate_limiting import enforce_otp_request_limits
from apps.authentication.domain.models import OtpChallenge
from apps.identities.public import identity_exists, normalize_identity_value

logger = logging.getLogger(__name__)

REQUESTABLE_PURPOSES = (OtpChallenge.Purpose.REGISTRATION, OtpChallenge.Purpose.LOGIN)


def request_otp(*, application_id, kind: str, value: str, purpose, client_ip: str) -> None:
    """Accept a request for a code. Every limit is applied here, the same way on every path.

    Whether a code is actually sent is decided later, in a background task, so the
    caller cannot tell from the response (or from its speed) whether the identity exists.
    """
    purpose = OtpChallenge.Purpose(purpose)
    if purpose not in REQUESTABLE_PURPOSES:
        raise ValueError("Only registration and login codes can be requested this way.")
    application = get_active_application(application_id)
    kind, value = normalize_identity_value(kind, value)
    enforce_otp_request_limits(
        application_id=application.id,
        kind=kind,
        value=value,
        purpose=purpose.value,
        client_ip=client_ip,
    )
    from apps.authentication.tasks import deliver_requested_otp_task

    deliver_requested_otp_task.delay(str(application.id), kind, value, purpose.value)


def deliver_requested_otp(*, application_id, kind: str, value: str, purpose: str) -> None:
    """Send a code only if it makes sense: new identity to register, existing one to log in."""
    purpose = OtpChallenge.Purpose(purpose)
    try:
        application = get_active_application(application_id)
    except ApplicationNotFound:
        return
    exists = identity_exists(application_id=application.id, kind=kind, value=value)
    if (purpose == OtpChallenge.Purpose.REGISTRATION and exists) or (
        purpose == OtpChallenge.Purpose.LOGIN and not exists
    ):
        return
    try:
        create_and_send_otp(application=application, kind=kind, value=value, purpose=purpose)
    except DELIVERY_ERRORS:
        # The challenge is already closed by create_and_send_otp. Never log the target.
        logger.warning("OTP delivery failed (kind=%s, purpose=%s).", kind, purpose.value)
