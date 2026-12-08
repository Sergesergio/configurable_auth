import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from rest_framework.test import APIClient

from apps.accounts.public import create_account
from apps.applications.public import register_application
from apps.tokens.public import start_session_tokens

pytestmark = pytest.mark.django_db

SESSION = "/v1/session"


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


def make_account():
    application = register_application(name="Shop", slug="shop")
    return create_account(application_id=application.id)


def bearer(pair):
    return {"HTTP_AUTHORIZATION": f"Bearer {pair.access_token}"}


def test_the_current_session_is_described():
    account = make_account()
    pair = start_session_tokens(account_id=account.id, user_agent="TestAgent/1.0")

    response = APIClient().get(SESSION, **bearer(pair))

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == pair.session_id
    assert body["account_id"] == str(account.id)
    assert body["application_id"] == str(account.application_id)
    assert body["user_agent"] == "TestAgent/1.0" and body["created_at"]


def test_the_current_session_needs_a_bearer_token():
    assert APIClient().get(SESSION).status_code == 401
    assert APIClient().delete(SESSION).status_code == 401


def test_deleting_the_current_session_signs_it_out_and_leaves_other_sessions_alone():
    account = make_account()
    first = start_session_tokens(account_id=account.id)
    second = start_session_tokens(account_id=account.id)

    response = APIClient().delete(SESSION, **bearer(first))

    assert response.status_code == 204
    assert APIClient().get("/v1/me", **bearer(first)).status_code == 401
    assert APIClient().get("/v1/me", **bearer(second)).status_code == 200
