import uuid
from types import SimpleNamespace

import pytest
from rest_framework.test import APIClient

from apps.applications.public import ApiKeyKind, create_api_key, register_application
from apps.audit.public import AuditEvents, find_events

pytestmark = pytest.mark.django_db

SHOP = {"name": "Shop", "slug": "shop"}


@pytest.fixture
def platform(settings):
    application = register_application(name="Platform", slug="platform")
    settings.PLATFORM_APPLICATION_ID = str(application.id)
    secret = create_api_key(
        application_id=application.id, kind=ApiKeyKind.SECRET, name="provisioning"
    )
    publishable = create_api_key(
        application_id=application.id, kind=ApiKeyKind.PUBLISHABLE, name="web"
    )
    return SimpleNamespace(application=application, secret=secret.key, publishable=publishable.key)


def keyed(key):
    return {"HTTP_X_API_KEY": key} if key else {}


def post(path, key, body=None):
    return APIClient().post(path, body or {}, format="json", **keyed(key))


def get(path, key):
    return APIClient().get(path, **keyed(key))


def test_only_the_platforms_secret_key_can_register_tenants(platform):
    other = register_application(name="Other", slug="other")
    other_secret = create_api_key(
        application_id=other.id, kind=ApiKeyKind.SECRET, name="server"
    ).key

    assert post("/v1/tenants", None, SHOP).status_code == 401
    assert post("/v1/tenants", platform.publishable, SHOP).status_code == 403
    assert post("/v1/tenants", other_secret, SHOP).status_code == 403
    assert post("/v1/tenants", platform.secret, SHOP).status_code == 201


def test_tenant_registration_is_off_until_a_platform_application_is_configured(platform, settings):
    settings.PLATFORM_APPLICATION_ID = ""

    assert post("/v1/tenants", platform.secret, SHOP).status_code == 403


def test_a_registered_tenant_gets_working_keys(platform):
    response = post("/v1/tenants", platform.secret, SHOP)

    assert response.status_code == 201
    assert response["Cache-Control"] == "no-store"
    body = response.json()
    assert body["name"] == "Shop" and body["slug"] == "shop"
    secret, publishable = body["keys"]["secret"], body["keys"]["publishable"]
    assert get("/v1/roles", secret).status_code == 200
    assert get("/v1/roles", publishable).status_code == 403
    assert get("/v1/methods", publishable).status_code == 200


def test_duplicate_reserved_and_malformed_tenants_are_rejected(platform):
    assert post("/v1/tenants", platform.secret, SHOP).status_code == 201
    assert post("/v1/tenants", platform.secret, SHOP).status_code == 409

    for body in (
        {"name": "X", "slug": "Bad Slug"},
        {"name": "X", "slug": "-x"},
        {"name": "X", "slug": "a" * 51},
        {"name": "X", "slug": "admin"},
        {"name": "  ", "slug": "blank-name"},
        {"slug": "no-name"},
    ):
        assert post("/v1/tenants", platform.secret, body).status_code == 400, body


def test_a_tenant_can_be_read_by_the_platform(platform):
    tenant_id = post("/v1/tenants", platform.secret, SHOP).json()["id"]

    response = get(f"/v1/tenants/{tenant_id}", platform.secret)

    assert response.status_code == 200
    assert response.json()["slug"] == "shop" and response.json()["is_active"] is True
    assert get(f"/v1/tenants/{uuid.uuid4()}", platform.secret).status_code == 404
    assert get(f"/v1/tenants/{tenant_id}", platform.publishable).status_code == 403


def test_extra_keys_can_be_issued_for_a_tenant(platform):
    tenant_id = post("/v1/tenants", platform.secret, SHOP).json()["id"]
    path = f"/v1/tenants/{tenant_id}/keys"

    issued = post(path, platform.secret, {"kind": "secret", "name": "second-server"})

    assert issued.status_code == 201
    assert get("/v1/roles", issued.json()["key"]).status_code == 200
    assert post(path, platform.secret, {"kind": "master"}).status_code == 400
    unknown = post(f"/v1/tenants/{uuid.uuid4()}/keys", platform.secret, {"kind": "secret"})
    assert unknown.status_code == 404


def test_tenant_registration_and_key_issuing_are_audited_with_the_api_key_as_actor(platform):
    tenant_id = post("/v1/tenants", platform.secret, SHOP).json()["id"]
    post(f"/v1/tenants/{tenant_id}/keys", platform.secret, {"kind": "publishable"})

    [registered] = find_events(event=AuditEvents.TENANT_REGISTERED, application_id=tenant_id)
    [issued] = find_events(event=AuditEvents.TENANT_KEY_ISSUED, application_id=tenant_id)
    assert registered.actor.startswith("api_key:") and registered.metadata == {"slug": "shop"}
    assert issued.metadata == {"kind": "publishable"}
