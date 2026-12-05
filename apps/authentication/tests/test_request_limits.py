import uuid

import pytest

from apps.authentication.application.rate_limiting import enforce_otp_request_limits
from apps.authentication.domain.exceptions import OtpCooldownActive, RateLimited

APP = uuid.uuid4()


def call(value="a@example.com", purpose="registration", ip="203.0.113.1", app=APP):
    enforce_otp_request_limits(
        application_id=app, kind="email", value=value, purpose=purpose, client_ip=ip
    )


def test_the_cooldown_applies_to_every_request_for_the_same_target(settings):
    settings.OTP_RESEND_COOLDOWN_SECONDS = 60
    call()
    with pytest.raises(OtpCooldownActive) as exc_info:
        call()
    assert exc_info.value.retry_after > 0


def test_the_cooldown_is_separate_per_purpose(settings):
    settings.OTP_RESEND_COOLDOWN_SECONDS = 60
    call(purpose="registration")
    call(purpose="login")


def test_a_zero_cooldown_disables_it(settings):
    settings.OTP_RESEND_COOLDOWN_SECONDS = 0
    call()
    call()


def test_a_refused_cooldown_request_does_not_use_up_the_identity_budget(settings):
    settings.OTP_RESEND_COOLDOWN_SECONDS = 60
    settings.OTP_IDENTITY_LIMIT = 2
    call()
    for _ in range(5):
        with pytest.raises(OtpCooldownActive):
            call()
    settings.OTP_RESEND_COOLDOWN_SECONDS = 0
    call()  # second identity hit: still allowed


def test_an_application_is_capped_across_identities(settings):
    settings.OTP_RESEND_COOLDOWN_SECONDS = 0
    settings.OTP_APP_LIMIT = 2
    call(value="a@example.com")
    call(value="b@example.com")
    with pytest.raises(RateLimited):
        call(value="c@example.com")


def test_the_application_cap_does_not_cross_applications(settings):
    settings.OTP_RESEND_COOLDOWN_SECONDS = 0
    settings.OTP_APP_LIMIT = 1
    call(app=uuid.uuid4())
    call(app=uuid.uuid4(), value="b@example.com")
