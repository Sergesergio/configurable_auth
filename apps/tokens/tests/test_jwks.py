import jwt
import pytest
from rest_framework.test import APIClient

from apps.tokens.public import issue_access_token
from apps.tokens.tests.helpers import make_session

pytestmark = pytest.mark.django_db


def test_jwks_is_public_and_never_contains_private_key_material():
    response = APIClient().get("/v1/.well-known/jwks.json", HTTP_ORIGIN="https://app.example.com")

    assert response.status_code == 200
    keys = response.json()["keys"]
    assert len(keys) == 1
    key = keys[0]
    assert (key["kty"], key["crv"], key["use"], key["alg"]) == ("EC", "P-256", "sig", "ES256")
    assert key["kid"] == "test-key"
    assert "d" not in key
    assert "max-age" in response["Cache-Control"]
    assert response["Access-Control-Allow-Origin"] == "*"


def test_integrators_can_verify_tokens_with_the_published_key(settings):
    session = make_session()
    token = issue_access_token(session_id=session.id).token
    published = APIClient().get("/v1/.well-known/jwks.json").json()["keys"][0]

    claims = jwt.decode(
        token,
        jwt.PyJWK(published).key,
        algorithms=["ES256"],
        audience=str(session.application_id),
        issuer=settings.JWT_ISSUER,
    )

    assert claims["sid"] == str(session.id)


def test_jwks_reports_unavailable_when_no_key_is_configured(settings):
    settings.JWT_PRIVATE_KEY_PEM = ""

    response = APIClient().get("/v1/.well-known/jwks.json")

    assert response.status_code == 503
