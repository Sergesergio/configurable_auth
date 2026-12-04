import re

import pytest

from apps.applications.public import register_application
from apps.authentication.domain.models import OtpChallenge
from apps.authentication.public import (
    OtpCooldownActive,
    OtpInvalid,
    OtpPurpose,
    issue_otp,
    verify_otp,
)
from apps.authentication.tests.fakes import RecordingSmsSender
from apps.notifications.public import SmsProviderNotConfigured

pytestmark = pytest.mark.django_db

EMAIL = "ada@example.com"
CLIENT_IP = "203.0.113.10"


@pytest.fixture(autouse=True)
def no_cooldown_by_default(settings):
    settings.OTP_RESEND_COOLDOWN_SECONDS = 0
    RecordingSmsSender.messages.clear()


@pytest.fixture
def application():
    return register_application(name="Shop", slug="shop")


def code_from(text):
    return re.search(r"\b(\d{6})\b", text).group(1)


def issue_email(application, value=EMAIL, purpose=OtpPurpose.LOGIN):
    return issue_otp(
        application_id=application.id,
        kind="email",
        value=value,
        purpose=purpose,
        client_ip=CLIENT_IP,
    )


def verify_email(application, code, value=EMAIL, purpose=OtpPurpose.LOGIN):
    return verify_otp(
        application_id=application.id, kind="email", value=value, purpose=purpose, code=code
    )


def wrong_code_for(code):
    return "000000" if code != "000000" else "111111"


def test_issue_sends_a_code_and_stores_only_its_hash(application, mailoutbox):
    issued = issue_email(application)

    code = code_from(mailoutbox[-1].body)
    challenge = OtpChallenge.objects.get(pk=issued.challenge_id)
    assert len(challenge.code_hash) == 64
    assert challenge.code_hash != code


def test_a_code_works_once(application, mailoutbox):
    issue_email(application)
    code = code_from(mailoutbox[-1].body)

    verified = verify_email(application, code)

    assert verified.value == EMAIL
    with pytest.raises(OtpInvalid):
        verify_email(application, code)


def test_the_target_is_normalized_before_matching(application, mailoutbox):
    issue_email(application, value="Ada@Example.COM")
    code = code_from(mailoutbox[-1].body)

    assert verify_email(application, code, value="ada@example.com").value == EMAIL


def test_too_many_wrong_attempts_lock_the_code(application, mailoutbox, settings):
    settings.OTP_MAX_ATTEMPTS = 3
    issue_email(application)
    code = code_from(mailoutbox[-1].body)

    for _ in range(3):
        with pytest.raises(OtpInvalid):
            verify_email(application, wrong_code_for(code))

    with pytest.raises(OtpInvalid):
        verify_email(application, code)


def test_an_expired_code_is_rejected(application, mailoutbox, settings):
    settings.OTP_TTL_SECONDS = 0
    issue_email(application)

    with pytest.raises(OtpInvalid):
        verify_email(application, code_from(mailoutbox[-1].body))


def test_resending_inside_the_cooldown_is_refused(application, settings):
    settings.OTP_RESEND_COOLDOWN_SECONDS = 60
    issue_email(application)

    with pytest.raises(OtpCooldownActive) as exc_info:
        issue_email(application)

    assert exc_info.value.retry_after > 0


def test_a_new_code_supersedes_the_previous_one(application, mailoutbox):
    issue_email(application)
    issue_email(application)
    second_code = code_from(mailoutbox[-1].body)

    assert OtpChallenge.objects.filter(closed_at__isnull=True).count() == 1
    assert verify_email(application, second_code).value == EMAIL


def test_a_code_is_bound_to_its_application(application, mailoutbox):
    other = register_application(name="Blog", slug="blog")
    issue_email(application)

    with pytest.raises(OtpInvalid):
        verify_email(other, code_from(mailoutbox[-1].body))


def test_a_code_is_bound_to_its_purpose(application, mailoutbox):
    issue_email(application, purpose=OtpPurpose.LOGIN)

    with pytest.raises(OtpInvalid):
        verify_email(application, code_from(mailoutbox[-1].body), purpose=OtpPurpose.REGISTRATION)


def test_phone_codes_go_through_the_sms_adapter(application, settings):
    settings.NOTIFICATIONS_SMS_SENDER = "apps.authentication.tests.fakes.RecordingSmsSender"
    issue_otp(
        application_id=application.id,
        kind="phone",
        value="+1 650 253 2222",
        purpose=OtpPurpose.LOGIN,
        client_ip=CLIENT_IP,
    )
    code = code_from(RecordingSmsSender.messages[-1].body)

    verified = verify_otp(
        application_id=application.id,
        kind="phone",
        value="+16502532222",
        purpose=OtpPurpose.LOGIN,
        code=code,
    )

    assert verified.value == "+16502532222"


def test_a_failed_delivery_closes_the_challenge(application, settings):
    settings.NOTIFICATIONS_SMS_SENDER = (
        "apps.notifications.infrastructure.sms.NotConfiguredSmsSender"
    )

    with pytest.raises(SmsProviderNotConfigured):
        issue_otp(
            application_id=application.id,
            kind="phone",
            value="+16502532222",
            purpose=OtpPurpose.LOGIN,
            client_ip=CLIENT_IP,
        )

    assert OtpChallenge.objects.filter(closed_at__isnull=True).count() == 0


def test_changing_the_hmac_key_invalidates_outstanding_codes(application, mailoutbox, settings):
    issue_email(application)
    code = code_from(mailoutbox[-1].body)
    settings.OTP_HMAC_KEY = "a-different-key"

    with pytest.raises(OtpInvalid):
        verify_email(application, code)
