import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.public import create_account
from apps.applications.public import ApiKeyKind, create_api_key, register_application
from apps.audit.public import AuditEvents, find_events
from apps.authorization.public import list_roles
from apps.tokens.public import start_session_tokens, verify_access_token

pytestmark = pytest.mark.django_db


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


def make_app(slug="shop"):
    application = register_application(name=slug.title(), slug=slug)
    secret = create_api_key(application_id=application.id, kind=ApiKeyKind.SECRET, name="server")
    publishable = create_api_key(
        application_id=application.id, kind=ApiKeyKind.PUBLISHABLE, name="browser"
    )
    return application, secret.key, publishable.key


def keyed(key):
    return {"HTTP_X_API_KEY": key} if key else {}


def get(path, key):
    return APIClient().get(path, **keyed(key))


def put(path, key, body):
    return APIClient().put(path, body, format="json", **keyed(key))


def delete(path, key):
    return APIClient().delete(path, **keyed(key))


EDITOR = {"description": "Writes posts", "permissions": ["posts.write", "posts.read"]}


def test_role_management_needs_a_secret_key():
    application, _, publishable = make_app()
    account = create_account(application_id=application.id)
    account_path = f"/v1/accounts/{account.id}/roles"

    assert get("/v1/roles", None).status_code == 401
    for path, caller in (
        ("/v1/roles", lambda p: get(p, publishable)),
        ("/v1/roles/editor", lambda p: put(p, publishable, EDITOR)),
        (account_path, lambda p: get(p, publishable)),
        (account_path, lambda p: put(p, publishable, {"roles": []})),
    ):
        assert caller(path).status_code == 403


def test_a_role_can_be_defined_listed_and_updated():
    _, secret, _ = make_app()

    created = put("/v1/roles/editor", secret, EDITOR)
    assert created.status_code == 200
    assert created.json() == {
        "name": "editor",
        "description": "Writes posts",
        "permissions": ["posts.read", "posts.write"],
    }
    assert [role["name"] for role in get("/v1/roles", secret).json()["roles"]] == ["editor"]

    updated = put("/v1/roles/editor", secret, {"permissions": ["posts.read"]})
    assert updated.json()["permissions"] == ["posts.read"]
    assert len(get("/v1/roles", secret).json()["roles"]) == 1


def test_invalid_role_definitions_are_rejected():
    _, secret, _ = make_app()

    assert put("/v1/roles/Bad", secret, EDITOR).status_code == 400
    assert put("/v1/roles/ok", secret, {"permissions": ["has space"]}).status_code == 400
    assert put("/v1/roles/ok", secret, {}).status_code == 400
    assert get("/v1/roles", secret).json() == {"roles": []}


def test_a_role_can_be_deleted_once():
    _, secret, _ = make_app()
    put("/v1/roles/editor", secret, EDITOR)

    assert delete("/v1/roles/editor", secret).status_code == 204
    assert delete("/v1/roles/editor", secret).status_code == 404


def test_roles_are_isolated_between_applications():
    _, shop_secret, _ = make_app("shop")
    _, blog_secret, _ = make_app("blog")
    put("/v1/roles/editor", shop_secret, EDITOR)

    assert get("/v1/roles", blog_secret).json() == {"roles": []}
    assert delete("/v1/roles/editor", blog_secret).status_code == 404
    assert len(get("/v1/roles", shop_secret).json()["roles"]) == 1


def test_account_roles_can_be_set_and_read():
    application, secret, _ = make_app()
    account = create_account(application_id=application.id)
    path = f"/v1/accounts/{account.id}/roles"
    put("/v1/roles/editor", secret, EDITOR)
    put("/v1/roles/viewer", secret, {"permissions": ["posts.read", "comments.read"]})

    response = put(path, secret, {"roles": ["viewer", "editor"]})

    assert response.status_code == 200
    expected = {
        "roles": ["editor", "viewer"],
        "permissions": ["comments.read", "posts.read", "posts.write"],
    }
    assert response.json() == expected
    assert get(path, secret).json() == expected


def test_unknown_roles_and_foreign_accounts_are_rejected():
    application, secret, _ = make_app("shop")
    other_application, _, _ = make_app("blog")
    account = create_account(application_id=application.id)
    foreign = create_account(application_id=other_application.id)

    assert put(f"/v1/accounts/{account.id}/roles", secret, {"roles": ["ghost"]}).status_code == 400
    assert get(f"/v1/accounts/{foreign.id}/roles", secret).status_code == 404
    assert put(f"/v1/accounts/{foreign.id}/roles", secret, {"roles": []}).status_code == 404


def test_roles_and_permissions_reach_the_token_and_the_profile():
    application, secret, _ = make_app()
    account = create_account(application_id=application.id)
    put("/v1/roles/editor", secret, EDITOR)
    put(f"/v1/accounts/{account.id}/roles", secret, {"roles": ["editor"]})

    pair = start_session_tokens(account_id=account.id)

    claims = verify_access_token(pair.access_token)
    assert claims.roles == ("editor",)
    assert claims.permissions == ("posts.read", "posts.write")
    me = APIClient().get("/v1/me", HTTP_AUTHORIZATION=f"Bearer {pair.access_token}").json()
    assert me["roles"] == ["editor"]
    assert me["permissions"] == ["posts.read", "posts.write"]


def test_operators_can_define_roles_in_the_admin(admin_client):
    application = register_application(name="Shop", slug="shop")

    response = admin_client.post(
        reverse("admin:authorization_role_add"),
        {
            "application": str(application.id),
            "name": "editor",
            "description": "Writes posts",
            "permissions": '["Posts.Write", "posts.read"]',
            "_save": "Save",
        },
        follow=True,
    )

    assert response.status_code == 200
    [role] = list_roles(application_id=application.id)
    assert role.permissions == ["posts.read", "posts.write"]
    [event] = find_events(event=AuditEvents.ROLE_DEFINED, application_id=application.id)
    assert event.actor.startswith("operator:") and event.metadata["created"] is True
