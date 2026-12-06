import re

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from rest_framework.test import APIClient

from apps.accounts.public import create_account
from apps.applications.public import ApiKeyKind, create_api_key, register_application
from apps.authentication.public import OtpPurpose, issue_otp
from apps.authentication.tests.fakes import RecordingSmsSender
from apps.identities.public import add_verified_identity, find_account_id, identity_exists
from apps.tokens.public import verify_access_token

pytestmark = pytest.mark.django_db

EMAIL = "ada@example.com"
IP = "203.0.113.10"
REGISTER = "/v1/registration/verify"
LOGIN = "/v1/login/verify"


@pytest.fixture(autouse=True)
def prepared(settings):
    settings.OTP_RESEND_COOLDOWN_SECONDS = 0
    RecordingSmsSender.messages.clear()
    key = ec.generate_private_key(ec.SECP256R1())
    settings.JWT_PRIVATE_KEY_PEM = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    settings.JWT_KEY_ID = "test-key"
    settings.JWT_RETIRED_PUBLIC_JWKS = []


def make_app(slug="shop"):
    application = register_application(name=slug.title(), slug=slug)
    key = create_api_key(
        application_id=application.id, kind=ApiKeyKind.PUBLISHABLE, name="browser"
    ).key
    return application, key


def send_code(application, purpose, mailoutbox, value=EMAIL):
    issue_otp(
        application_id=application.id, kind="email", value=value, purpose=purpose, client_ip=IP
    )
    return re.search(r"\b(\d{6})\b", mailoutbox[-1].body).group(1)


def verify(path, key, code, value=EMAIL, kind="email"):
    body = {"kind": kind, "value": value, "code": code}
    return APIClient().post(path, body, format="json", HTTP_X_API_KEY=key)


def wrong_code(code):
    return "000000" if code != "000000" else "111111"


def test_registration_creates_the_account_and_signs_the_user_in(mailoutbox):
    application, key = make_app()
    code = send_code(application, OtpPurpose.REGISTRATION, mailoutbox)

    response = verify(REGISTER, key, code)

    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "Bearer"
    claims = verify_access_token(body["access_token"], application_id=application.id)
    assert claims.account_id == body["account_id"]
    found = find_account_id(application_id=application.id, kind="email", value=EMAIL)
    assert str(found) == body["account_id"]
    assert response["Cache-Control"] == "no-store"


def test_a_registration_code_works_only_once(mailoutbox):
    application, key = make_app()
    code = send_code(application, OtpPurpose.REGISTRATION, mailoutbox)

    assert verify(REGISTER, key, code).status_code == 201
    assert verify(REGISTER, key, code).status_code == 400


def test_wrong_codes_are_rejected_and_too_many_lock_the_code(mailoutbox, settings):
    settings.OTP_MAX_ATTEMPTS = 2
    application, key = make_app()
    code = send_code(application, OtpPurpose.REGISTRATION, mailoutbox)

    assert verify(REGISTER, key, wrong_code(code)).status_code == 400
    assert verify(REGISTER, key, wrong_code(code)).status_code == 400
    assert verify(REGISTER, key, code).status_code == 400
    assert not identity_exists(application_id=application.id, kind="email", value=EMAIL)


def test_registering_an_identity_that_appeared_in_the_meantime_conflicts(mailoutbox):
    application, key = make_app()
    code = send_code(application, OtpPurpose.REGISTRATION, mailoutbox)
    existing = create_account(application_id=application.id)
    add_verified_identity(account_id=existing.id, kind="email", value=EMAIL)

    response = verify(REGISTER, key, code)

    assert response.status_code == 409


def test_login_signs_an_existing_user_in(mailoutbox):
    application, key = make_app()
    registered = verify(
        REGISTER, key, send_code(application, OtpPurpose.REGISTRATION, mailoutbox)
    ).json()

    response = verify(LOGIN, key, send_code(application, OtpPurpose.LOGIN, mailoutbox))

    assert response.status_code == 200
    body = response.json()
    assert body["account_id"] == registered["account_id"]
    first_session = verify_access_token(registered["access_token"]).session_id
    assert verify_access_token(body["access_token"]).session_id != first_session


def test_login_never_creates_an_account(mailoutbox):
    application, key = make_app()
    code = send_code(application, OtpPurpose.LOGIN, mailoutbox)

    assert verify(LOGIN, key, code).status_code == 400
    assert not identity_exists(application_id=application.id, kind="email", value=EMAIL)


def test_a_code_does_not_work_for_the_other_flow(mailoutbox):
    application, key = make_app()
    registration_code = send_code(application, OtpPurpose.REGISTRATION, mailoutbox)
    login_code = send_code(application, OtpPurpose.LOGIN, mailoutbox)

    assert verify(LOGIN, key, registration_code).status_code == 400
    assert verify(REGISTER, key, login_code).status_code == 400


def test_a_code_is_bound_to_its_application(mailoutbox):
    application, _ = make_app("shop")
    _, other_key = make_app("blog")
    code = send_code(application, OtpPurpose.REGISTRATION, mailoutbox)

    assert verify(REGISTER, other_key, code).status_code == 400
    assert not identity_exists(application_id=application.id, kind="email", value=EMAIL)


def test_verification_is_rate_limited_per_ip(settings):
    settings.VERIFY_IP_LIMIT = 2
    _, key = make_app()

    statuses = [verify(REGISTER, key, "000000").status_code for _ in range(2)]
    limited = verify(REGISTER, key, "000000")

    assert statuses == [400, 400]
    assert limited.status_code == 429
    assert int(limited["Retry-After"]) > 0


def test_verification_reports_unavailable_when_the_limiter_is_down(settings):
    settings.RATE_LIMITER = "apps.authentication.tests.fakes.BrokenRateLimiter"
    _, key = make_app()

    assert verify(REGISTER, key, "000000").status_code == 503


def test_missing_or_invalid_fields_are_validation_errors():
    _, key = make_app()
    client = APIClient()

    missing = client.post(
        REGISTER, {"kind": "email", "value": EMAIL}, format="json", HTTP_X_API_KEY=key
    )
    bad_kind = verify(REGISTER, key, "123456", kind="fax")

    assert missing.status_code == 400
    assert bad_kind.status_code == 400


def test_phone_registration_works_end_to_end(settings):
    settings.NOTIFICATIONS_SMS_SENDER = "apps.authentication.tests.fakes.RecordingSmsSender"
    application, key = make_app()
    issue_otp(
        application_id=application.id,
        kind="phone",
        value="+1 650 253 2222",
        purpose=OtpPurpose.REGISTRATION,
        client_ip=IP,
    )
    code = re.search(r"\b(\d{6})\b", RecordingSmsSender.messages[-1].body).group(1)

    response = verify(REGISTER, key, code, value="+1 650 253 2222", kind="phone")

    assert response.status_code == 201
    found = find_account_id(application_id=application.id, kind="phone", value="+16502532222")
    assert found is not None
