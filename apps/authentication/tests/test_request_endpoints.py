import re

import pytest
from rest_framework.test import APIClient

from apps.accounts.public import create_account
from apps.applications.public import ApiKeyKind, create_api_key, register_application
from apps.authentication.public import OtpPurpose, verify_otp
from apps.identities.public import IdentityKind, add_identity

pytestmark = pytest.mark.django_db

REGISTRATION = "/v1/registration/otp"
LOGIN = "/v1/login/otp"


@pytest.fixture(autouse=True)
def eager_celery(settings):
    """Run background tasks inline so tests can read the sent email."""
    from config import celery_app

    settings.OTP_RESEND_COOLDOWN_SECONDS = 0
    old = (celery_app.conf.task_always_eager, celery_app.conf.task_eager_propagates)
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True
    yield
    celery_app.conf.task_always_eager, celery_app.conf.task_eager_propagates = old


@pytest.fixture
def application():
    return register_application(name="Shop", slug="shop")


@pytest.fixture
def key(application):
    return create_api_key(application_id=application.id, kind=ApiKeyKind.SECRET, name="t").key


@pytest.fixture
def api():
    return APIClient()


def post(api, path, key, value="new@example.com", kind="email"):
    return api.post(path, {"kind": kind, "value": value}, format="json", HTTP_X_API_KEY=key)


def add_existing(application, value="ada@example.com"):
    account = create_account(application_id=application.id)
    add_identity(account_id=account.id, kind=IdentityKind.EMAIL, value=value)


def test_a_key_is_required(api):
    assert api.post(REGISTRATION, {"kind": "email", "value": "a@example.com"}).status_code == 401


def test_registration_of_a_new_identity_sends_a_code(api, key, mailoutbox):
    response = post(api, REGISTRATION, key)
    assert response.status_code == 202
    assert len(mailoutbox) == 1


def test_registration_of_an_existing_identity_sends_nothing(api, application, key, mailoutbox):
    add_existing(application)
    response = post(api, REGISTRATION, key, value="ada@example.com")
    assert response.status_code == 202
    assert mailoutbox == []


def test_login_of_an_existing_identity_sends_a_code(api, application, key, mailoutbox):
    add_existing(application)
    response = post(api, LOGIN, key, value="ada@example.com")
    assert response.status_code == 202
    assert len(mailoutbox) == 1


def test_login_of_an_unknown_identity_sends_nothing(api, key, mailoutbox):
    response = post(api, LOGIN, key, value="ghost@example.com")
    assert response.status_code == 202
    assert mailoutbox == []


def test_the_answer_is_identical_whether_or_not_the_identity_exists(api, application, key):
    add_existing(application)
    for path in (REGISTRATION, LOGIN):
        known = post(api, path, key, value="ada@example.com")
        unknown = post(api, path, key, value="ghost@example.com")
        assert known.status_code == unknown.status_code == 202
        assert known.json() == unknown.json()


def test_publishable_keys_can_request_codes(api, application, mailoutbox):
    key = create_api_key(application_id=application.id, kind=ApiKeyKind.PUBLISHABLE, name="b").key
    assert post(api, REGISTRATION, key).status_code == 202
    assert len(mailoutbox) == 1


def test_an_unknown_kind_is_rejected(api, key):
    assert post(api, REGISTRATION, key, kind="fax").status_code == 400


def test_an_invalid_value_is_rejected(api, key):
    assert post(api, REGISTRATION, key, value="nope").status_code == 400


def test_the_cooldown_returns_429_with_retry_after(api, key, settings):
    settings.OTP_RESEND_COOLDOWN_SECONDS = 60
    assert post(api, REGISTRATION, key).status_code == 202
    response = post(api, REGISTRATION, key)
    assert response.status_code == 429
    assert int(response["Retry-After"]) > 0


def test_requests_are_refused_when_the_limiter_is_down(api, key, settings):
    settings.RATE_LIMITER = "apps.authentication.tests.fakes.BrokenRateLimiter"
    assert post(api, REGISTRATION, key).status_code == 503


def test_the_emailed_code_completes_verification(api, application, key, mailoutbox):
    post(api, REGISTRATION, key, value="new@example.com")
    code = re.search(r"\b(\d{6})\b", mailoutbox[0].body).group(1)
    verified = verify_otp(
        application_id=application.id,
        kind="email",
        value="new@example.com",
        purpose=OtpPurpose.REGISTRATION,
        code=code,
    )
    assert verified.value == "new@example.com"
