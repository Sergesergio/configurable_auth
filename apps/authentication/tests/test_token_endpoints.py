import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from rest_framework.test import APIClient

from apps.accounts.public import create_account
from apps.applications.public import ApiKeyKind, create_api_key, register_application
from apps.sessions.public import SessionNotActive, get_active_session
from apps.tokens.public import start_session_tokens, verify_access_token

pytestmark = pytest.mark.django_db

REFRESH = "/v1/token/refresh"
LOGOUT = "/v1/logout"


@pytest.fixture(autouse=True)
def signing_key(settings):
    key = ec.generate_private_key(ec.SECP256R1())
    settings.JWT_PRIVATE_KEY_PEM = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    settings.JWT_KEY_ID = "test-key"
    settings.JWT_RETIRED_PUBLIC_JWKS = []


def make_env(slug="shop"):
    application = register_application(name=slug.title(), slug=slug)
    key = create_api_key(
        application_id=application.id, kind=ApiKeyKind.PUBLISHABLE, name="browser"
    ).key
    account = create_account(application_id=application.id)
    return application, key, account


def post(path, key, body):
    client = APIClient()
    headers = {"HTTP_X_API_KEY": key} if key else {}
    return client.post(path, body, format="json", **headers)


def test_refresh_returns_a_new_working_pair():
    application, key, account = make_env()
    pair = start_session_tokens(account_id=account.id)

    response = post(REFRESH, key, {"refresh_token": pair.refresh_token})

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "Bearer"
    assert body["refresh_token"] != pair.refresh_token
    claims = verify_access_token(body["access_token"], application_id=application.id)
    assert claims.session_id == pair.session_id
    assert response["Cache-Control"] == "no-store"


def test_refresh_rejects_an_invalid_token():
    _, key, _ = make_env()

    response = post(REFRESH, key, {"refresh_token": "rt_not-a-real-token"})

    assert response.status_code == 401


def test_refresh_requires_an_api_key():
    _, _, account = make_env()
    pair = start_session_tokens(account_id=account.id)

    response = post(REFRESH, None, {"refresh_token": pair.refresh_token})

    assert response.status_code == 401


def test_a_refresh_token_does_not_work_with_another_applications_key():
    _, key, account = make_env("shop")
    _, other_key, _ = make_env("blog")
    pair = start_session_tokens(account_id=account.id)

    assert post(REFRESH, other_key, {"refresh_token": pair.refresh_token}).status_code == 401
    assert post(REFRESH, key, {"refresh_token": pair.refresh_token}).status_code == 200


def test_reusing_an_old_refresh_token_ends_the_session():
    _, key, account = make_env()
    first = start_session_tokens(account_id=account.id)
    renewed = post(REFRESH, key, {"refresh_token": first.refresh_token}).json()

    replay = post(REFRESH, key, {"refresh_token": first.refresh_token})
    latest = post(REFRESH, key, {"refresh_token": renewed["refresh_token"]})

    assert replay.status_code == 401
    assert latest.status_code == 401


def test_logout_ends_the_session_and_is_idempotent():
    _, key, account = make_env()
    pair = start_session_tokens(account_id=account.id)

    assert post(LOGOUT, key, {"refresh_token": pair.refresh_token}).status_code == 204
    assert post(REFRESH, key, {"refresh_token": pair.refresh_token}).status_code == 401
    assert post(LOGOUT, key, {"refresh_token": pair.refresh_token}).status_code == 204
    assert post(LOGOUT, key, {"refresh_token": "garbage"}).status_code == 204
    with pytest.raises(SessionNotActive):
        get_active_session(pair.session_id)


def test_refresh_is_rate_limited_per_ip(settings):
    settings.REFRESH_IP_LIMIT = 2
    _, key, _ = make_env()

    statuses = [post(REFRESH, key, {"refresh_token": "rt_nope"}).status_code for _ in range(2)]
    limited = post(REFRESH, key, {"refresh_token": "rt_nope"})

    assert statuses == [401, 401]
    assert limited.status_code == 429
    assert int(limited["Retry-After"]) > 0


def test_refresh_reports_unavailable_when_the_limiter_is_down(settings):
    settings.RATE_LIMITER = "apps.authentication.tests.fakes.BrokenRateLimiter"
    _, key, _ = make_env()

    response = post(REFRESH, key, {"refresh_token": "rt_nope"})

    assert response.status_code == 503


def test_a_missing_refresh_token_is_a_validation_error():
    _, key, _ = make_env()

    assert post(REFRESH, key, {}).status_code == 400
    assert post(LOGOUT, key, {}).status_code == 400
