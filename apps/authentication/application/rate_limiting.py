from django.conf import settings
from django.utils.module_loading import import_string

from apps.authentication.domain.exceptions import OtpCooldownActive, RateLimited
from apps.authentication.domain.keys import rate_limit_key


def enforce_otp_request_limits(
    *, application_id, kind: str, value: str, purpose: str, client_ip: str
) -> None:
    """Apply every limit to a code request, in the same order on every path.

    Raises RateLimited, or OtpCooldownActive for the resend cooldown. Because the
    cooldown is counted here and not from stored codes, it applies to every request,
    whether or not a code is actually sent.
    """
    if not client_ip:
        raise ValueError("client_ip is required: OTP requests are always rate limited.")
    limiter = import_string(settings.RATE_LIMITER)()

    def hit(scope, parts, limit, window):
        key = rate_limit_key(secret=settings.OTP_HMAC_KEY, scope=scope, parts=parts)
        return limiter.hit(key, limit, window)

    result = hit("otp-ip", (client_ip,), settings.OTP_IP_LIMIT, settings.OTP_IP_WINDOW_SECONDS)
    if not result.allowed:
        raise RateLimited(result.retry_after)

    cooldown = settings.OTP_RESEND_COOLDOWN_SECONDS
    if cooldown > 0:
        result = hit("otp-cooldown", (application_id, kind, value, purpose), 1, cooldown)
        if not result.allowed:
            raise OtpCooldownActive(result.retry_after)

    result = hit(
        "otp-identity",
        (application_id, kind, value),
        settings.OTP_IDENTITY_LIMIT,
        settings.OTP_IDENTITY_WINDOW_SECONDS,
    )
    if not result.allowed:
        raise RateLimited(result.retry_after)

    result = hit(
        "otp-app", (application_id,), settings.OTP_APP_LIMIT, settings.OTP_APP_WINDOW_SECONDS
    )
    if not result.allowed:
        raise RateLimited(result.retry_after)


def enforce_refresh_limit(*, client_ip: str) -> None:
    """Limit token refresh and sign-out calls per client IP."""
    if not client_ip:
        raise ValueError("client_ip is required: token requests are always rate limited.")
    limiter = import_string(settings.RATE_LIMITER)()
    key = rate_limit_key(secret=settings.OTP_HMAC_KEY, scope="refresh-ip", parts=(client_ip,))
    result = limiter.hit(key, settings.REFRESH_IP_LIMIT, settings.REFRESH_IP_WINDOW_SECONDS)
    if not result.allowed:
        raise RateLimited(result.retry_after)


def enforce_verify_limit(*, client_ip: str) -> None:
    """Limit code verification attempts per client IP (each code also has its own attempt cap)."""
    if not client_ip:
        raise ValueError("client_ip is required: verification is always rate limited.")
    limiter = import_string(settings.RATE_LIMITER)()
    key = rate_limit_key(secret=settings.OTP_HMAC_KEY, scope="verify-ip", parts=(client_ip,))
    result = limiter.hit(key, settings.VERIFY_IP_LIMIT, settings.VERIFY_IP_WINDOW_SECONDS)
    if not result.allowed:
        raise RateLimited(result.retry_after)
