import math
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.applications.public import get_active_application
from apps.authentication.application.rate_limiting import enforce_otp_request_limits
from apps.authentication.domain.codes import compute_hash, generate_code, hashes_match
from apps.authentication.domain.exceptions import OtpCooldownActive, OtpInvalid
from apps.authentication.domain.models import OtpChallenge
from apps.authentication.domain.results import IssuedOtp, VerifiedOtp
from apps.identities.public import normalize_identity_value
from apps.notifications.public import (
    DeliveryFailed,
    SmsProviderNotConfigured,
    send_email,
    send_sms,
)

DELIVERY_ERRORS = (DeliveryFailed, SmsProviderNotConfigured)


def _hash_for(*, challenge_id, application_id, purpose, kind, value, code) -> str:
    return compute_hash(
        key=settings.OTP_HMAC_KEY,
        challenge_id=challenge_id,
        application_id=application_id,
        purpose=purpose,
        kind=kind,
        value=value,
        code=code,
    )


def _deliver(kind: str, value: str, code: str) -> None:
    minutes = max(1, settings.OTP_TTL_SECONDS // 60)
    text = f"Your verification code is {code}. It is valid for {minutes} minute(s)."
    if kind == "email":
        send_email(to=value, subject="Your verification code", body=text)
    else:
        send_sms(to=value, body=text)


def issue_otp(*, application_id, kind: str, value: str, purpose, client_ip: str) -> IssuedOtp:
    purpose = OtpChallenge.Purpose(purpose)
    application = get_active_application(application_id)
    kind, value = normalize_identity_value(kind, value)
    enforce_otp_request_limits(
        application_id=application.id, kind=kind, value=value, client_ip=client_ip
    )
    target = {
        "application_id": application.id,
        "kind": kind,
        "value": value,
        "purpose": purpose.value,
    }
    now = timezone.now()
    cooldown = timedelta(seconds=settings.OTP_RESEND_COOLDOWN_SECONDS)
    code = generate_code(settings.OTP_LENGTH)
    challenge_id = uuid.uuid4()

    with transaction.atomic():
        recent = (
            OtpChallenge.objects.select_for_update()
            .filter(**target, created_at__gt=now - cooldown)
            .order_by("-created_at")
            .first()
        )
        if recent is not None:
            wait = (recent.created_at + cooldown - now).total_seconds()
            raise OtpCooldownActive(max(1, math.ceil(wait)))
        OtpChallenge.objects.filter(**target, closed_at__isnull=True).update(closed_at=now)
        challenge = OtpChallenge.objects.create(
            id=challenge_id,
            **target,
            code_hash=_hash_for(
                challenge_id=challenge_id,
                application_id=application.id,
                purpose=purpose.value,
                kind=kind,
                value=value,
                code=code,
            ),
            expires_at=now + timedelta(seconds=settings.OTP_TTL_SECONDS),
        )

    try:
        _deliver(kind, value, code)
    except DELIVERY_ERRORS:
        OtpChallenge.objects.filter(pk=challenge.pk).update(closed_at=timezone.now())
        raise
    return IssuedOtp(challenge_id=challenge.id, expires_at=challenge.expires_at)


def verify_otp(*, application_id, kind: str, value: str, purpose, code: str) -> VerifiedOtp:
    purpose = OtpChallenge.Purpose(purpose)
    application = get_active_application(application_id)
    kind, value = normalize_identity_value(kind, value)
    now = timezone.now()

    with transaction.atomic():
        challenge = (
            OtpChallenge.objects.select_for_update()
            .filter(
                application_id=application.id,
                kind=kind,
                value=value,
                purpose=purpose.value,
                closed_at__isnull=True,
                expires_at__gt=now,
            )
            .order_by("-created_at")
            .first()
        )
        ok = False
        if challenge is not None:
            challenge.attempts += 1
            expected = _hash_for(
                challenge_id=challenge.id,
                application_id=challenge.application_id,
                purpose=challenge.purpose,
                kind=challenge.kind,
                value=challenge.value,
                code=code.strip(),
            )
            ok = hashes_match(challenge.code_hash, expected)
            if ok or challenge.attempts >= settings.OTP_MAX_ATTEMPTS:
                challenge.closed_at = now
            challenge.save(update_fields=["attempts", "closed_at"])

    # Raised after the transaction commits so a wrong attempt is always counted.
    if not ok:
        raise OtpInvalid()
    return VerifiedOtp(application_id=application.id, kind=kind, value=value, purpose=purpose.value)
