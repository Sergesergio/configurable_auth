import pytest
from rest_framework.test import APIClient

from apps.applications.public import (
    ApiKeyKind,
    create_api_key,
    register_application,
    revoke_api_key,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def application():
    return register_application(name="Shop", slug="shop")


@pytest.fixture
def api():
    return APIClient()


def make_key(application, kind=ApiKeyKind.SECRET):
    return create_api_key(application_id=application.id, kind=kind, name="test")


def test_whoami_requires_an_api_key(api):
    response = api.get("/v1/whoami")

    assert response.status_code == 401


def test_whoami_with_a_secret_key(api, application):
    response = api.get("/v1/whoami", HTTP_X_API_KEY=make_key(application).key)

    assert response.status_code == 200
    body = response.json()
    assert body["application"]["slug"] == "shop"
    assert body["key_kind"] == "secret"
    assert body["client_ip"]


def test_whoami_with_a_publishable_key(api, application):
    key = make_key(application, ApiKeyKind.PUBLISHABLE).key

    response = api.get("/v1/whoami", HTTP_X_API_KEY=key)

    assert response.status_code == 200
    assert response.json()["key_kind"] == "publishable"


def test_an_invalid_key_is_rejected(api):
    response = api.get("/v1/whoami", HTTP_X_API_KEY="sk_" + "0" * 12 + "_" + "0" * 48)

    assert response.status_code == 401


def test_a_revoked_key_is_rejected(api, application):
    created = make_key(application)
    revoke_api_key(created.api_key.id)

    response = api.get("/v1/whoami", HTTP_X_API_KEY=created.key)

    assert response.status_code == 401


def test_cors_preflight_is_answered_without_a_key(api):
    response = api.options(
        "/v1/whoami",
        HTTP_ORIGIN="https://app.example.com",
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET",
        HTTP_ACCESS_CONTROL_REQUEST_HEADERS="x-api-key",
    )

    assert response.status_code == 204
    assert response["Access-Control-Allow-Origin"] == "*"
    assert "X-API-Key" in response["Access-Control-Allow-Headers"]


def test_api_responses_carry_cors_headers_even_when_unauthorized(api):
    api_response = api.get("/v1/whoami", HTTP_ORIGIN="https://app.example.com")
    other_response = api.get("/health/", HTTP_ORIGIN="https://app.example.com")

    assert api_response.status_code == 401
    assert api_response["Access-Control-Allow-Origin"] == "*"
    assert "Access-Control-Allow-Origin" not in other_response


def test_the_schema_is_public_and_documents_the_api_key_scheme(api):
    response = api.get("/v1/schema/?format=json")

    assert response.status_code == 200
    body = response.content.decode()
    assert "ApiKeyAuth" in body and "X-API-Key" in body
