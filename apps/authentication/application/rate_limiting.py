from django.conf import settings
from django.utils.module_loading import import_string

from apps.authentication.domain.exceptions import RateLimited
from apps.authentication.domain.keys import rate_limit_key


def enforce_otp_request_limits(*, application_id, kind: str, value: str, client_ip: str) -> None:
    """Raise RateLimited if this client or this identity is requesting codes too often."""
    if not client_ip:
        raise ValueError("client_ip is required: OTP requests are always rate limited.")
    limiter = import_string(settings.RATE_LIMITER)()
    checks = [
        ("otp-ip", (client_ip,), settings.OTP_IP_LIMIT, settings.OTP_IP_WINDOW_SECONDS),
        (
            "otp-identity",
            (application_id, kind, value),
            settings.OTP_IDENTITY_LIMIT,
            settings.OTP_IDENTITY_WINDOW_SECONDS,
        ),
    ]
    for scope, parts, limit, window in checks:
        key = rate_limit_key(secret=settings.OTP_HMAC_KEY, scope=scope, parts=parts)
        result = limiter.hit(key, limit, window)
        if not result.allowed:
            raise RateLimited(result.retry_after)
