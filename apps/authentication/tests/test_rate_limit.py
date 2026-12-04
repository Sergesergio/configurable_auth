import pytest

from apps.applications.public import register_application
from apps.authentication.domain.keys import rate_limit_key
from apps.authentication.public import (
    OtpPurpose,
    RateLimited,
    RateLimiterUnavailable,
    issue_otp,
)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def no_cooldown(settings):
    settings.OTP_RESEND_COOLDOWN_SECONDS = 0


@pytest.fixture
def application():
    return register_application(name="Shop", slug="shop")


def issue(application, email="ada@example.com", ip="203.0.113.10"):
    return issue_otp(
        application_id=application.id,
        kind="email",
        value=email,
        purpose=OtpPurpose.LOGIN,
        client_ip=ip,
    )


def test_an_identity_is_limited_per_window(application, settings, mailoutbox):
    settings.OTP_IDENTITY_LIMIT = 2
    issue(application)
    issue(application)

    with pytest.raises(RateLimited) as exc_info:
        issue(application)

    assert exc_info.value.retry_after > 0
    assert len(mailoutbox) == 2


def test_the_identity_limit_does_not_cross_applications(application, settings):
    settings.OTP_IDENTITY_LIMIT = 1
    other = register_application(name="Blog", slug="blog")
    issue(application)

    issue(other)  # a different application has its own counter


def test_a_client_ip_is_limited_across_identities(application, settings, mailoutbox):
    settings.OTP_IP_LIMIT = 2
    issue(application, email="a@example.com")
    issue(application, email="b@example.com")

    with pytest.raises(RateLimited):
        issue(application, email="c@example.com")
    issue(application, email="c@example.com", ip="198.51.100.7")


def test_a_client_ip_is_required(application):
    with pytest.raises(ValueError):
        issue(application, ip="")


def test_requests_are_refused_when_the_limiter_is_down(application, settings, mailoutbox):
    settings.RATE_LIMITER = "apps.authentication.tests.fakes.BrokenRateLimiter"

    with pytest.raises(RateLimiterUnavailable):
        issue(application)

    assert mailoutbox == []


def test_rate_limit_keys_hide_the_raw_values_and_depend_on_the_secret():
    key = rate_limit_key(
        secret="s1", scope="otp-identity", parts=["app", "email", "ada@example.com"]
    )

    assert "ada" not in key and "example" not in key
    assert key.startswith("rl:otp-identity:")
    assert key != rate_limit_key(
        secret="s2", scope="otp-identity", parts=["app", "email", "ada@example.com"]
    )
