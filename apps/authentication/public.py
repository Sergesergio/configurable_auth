"""Public interface of the authentication module.

Other modules may import only from this file.
"""

from apps.authentication.application.otp import issue_otp, verify_otp
from apps.authentication.application.otp_request import request_otp
from apps.authentication.domain.exceptions import (
    OtpCooldownActive,
    OtpInvalid,
    RateLimited,
    RateLimiterUnavailable,
)
from apps.authentication.domain.models import OtpChallenge

OtpPurpose = OtpChallenge.Purpose

__all__ = [
    "OtpCooldownActive",
    "OtpInvalid",
    "OtpPurpose",
    "RateLimited",
    "RateLimiterUnavailable",
    "issue_otp",
    "request_otp",
    "verify_otp",
]
