from types import SimpleNamespace

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from rest_framework.test import APIClient

from apps.accounts.public import create_account
from apps.applications.public import ApiKeyKind, create_api_key, register_application
from apps.audit.public import AuditEvents, find_events, record_event
from apps.authentication.domain.models import OtpChallenge
from apps.authorization.public import set_account_roles, upsert_role
from apps.identities.public import add_verified_identity, find_account_id
from apps.sessions.public import list_active_sessions
from apps.tokens.public import start_session_tokens

pytestmark = pytest.mark.django_db

EMAIL = "ada@example.com"
IP = "203.0.113.50"


@pytest.fixture(autouse=True)
def prepared(settings):
    key = ec.generate_private_key(ec.SECP256R1())
    settings.JWT_PRIVATE_KEY_PEM = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    settings.JWT_KEY_ID = "test-key"
    settings.JWT_RETIRED_PUBLIC_JWKS = []


def make_world(slug="shop"):
    application = register_application(name=slug.title(), slug=slug)
    secret = create_api_key(application_id=application.id, kind=ApiKeyKind.SECRET, name="server")
    publishable = create_api_key(
        application_id=application.id, kind=ApiKeyKind.PUBLISHABLE, name="browser"
    )
    account = create_account(application_id=application.id)
    add_verified_identity(account_id=account.id, kind="email", value=EMAIL)
    upsert_role(application_id=application.id, name="editor", permissions=["posts.write"])
    set_account_roles(application_id=application.id, account_id=account.id, role_names=["editor"])
    return SimpleNamespace(
        application=application,
        secret=secret.key,
        publishable=publishable.key,
        account=account,
        pair=start_session_tokens(account_id=account.id),
    )


def call(method, path, *, key=None, bearer=None):
    headers = {}
    if key:
        headers["HTTP_X_API_KEY"] = key
    if bearer:
        headers["HTTP_AUTHORIZATION"] = f"Bearer {bearer}"
    return getattr(APIClient(), method)(path, **headers)


def endpoints(account):
    base = f"/v1/accounts/{account.id}"
    return [
        ("get", base),
        ("post", f"{base}/disable"),
        ("post", f"{base}/enable"),
        ("get", f"{base}/export"),
        ("delete", base),
    ]


def test_account_management_needs_a_secret_key():
    world = make_world()

    for method, path in endpoints(world.account):
        assert call(method, path).status_code == 401
        assert call(method, path, key=world.publishable).status_code == 403
    assert call("get", f"/v1/accounts/{world.account.id}", key=world.secret).status_code == 200


def test_the_account_summary_lists_identities_roles_and_sessions():
    world = make_world()

    response = call("get", f"/v1/accounts/{world.account.id}", key=world.secret)

    body = response.json()
    assert body["id"] == str(world.account.id) and body["status"] == "active"
    assert [identity["value"] for identity in body["identities"]] == [EMAIL]
    assert body["roles"] == ["editor"] and body["permissions"] == ["posts.write"]
    assert body["active_sessions"] == 1


def test_disabling_ends_access_at_once_and_enabling_restores_it():
    world = make_world()
    base = f"/v1/accounts/{world.account.id}"
    assert call("get", "/v1/me", bearer=world.pair.access_token).status_code == 200

    disabled = call("post", f"{base}/disable", key=world.secret)
    again = call("post", f"{base}/disable", key=world.secret)

    assert disabled.json() == {"id": str(world.account.id), "status": "disabled"}
    assert again.status_code == 200
    assert call("get", "/v1/me", bearer=world.pair.access_token).status_code == 401
    refresh = APIClient().post(
        "/v1/token/refresh",
        {"refresh_token": world.pair.refresh_token},
        format="json",
        HTTP_X_API_KEY=world.publishable,
    )
    assert refresh.status_code == 401
    assert call("post", f"{base}/enable", key=world.secret).json()["status"] == "active"
    assert call("get", "/v1/me", bearer=world.pair.access_token).status_code == 200


def test_status_changes_are_audited_with_the_api_key_as_actor():
    world = make_world()
    base = f"/v1/accounts/{world.account.id}"

    call("post", f"{base}/disable", key=world.secret)
    call("post", f"{base}/disable", key=world.secret)
    call("post", f"{base}/enable", key=world.secret)

    [disabled] = find_events(event=AuditEvents.ACCOUNT_DISABLED, account_id=world.account.id)
    [enabled] = find_events(event=AuditEvents.ACCOUNT_ENABLED, account_id=world.account.id)
    assert disabled.actor.startswith("api_key:") and enabled.actor.startswith("api_key:")


def test_erasing_an_account_removes_its_data_and_scrubs_the_audit_trail():
    world = make_world()
    OtpChallenge.objects.create(
        application_id=world.application.id,
        kind="email",
        value=EMAIL,
        purpose="login",
        code_hash="x" * 64,
        expires_at=world.account.created_at,
    )
    record_event(
        AuditEvents.LOGIN_SUCCEEDED,
        account_id=world.account.id,
        application_id=world.application.id,
        ip_address=IP,
        target_kind="email",
        target_value=EMAIL,
    )

    response = call("delete", f"/v1/accounts/{world.account.id}", key=world.secret)

    assert response.status_code == 204
    assert call("get", f"/v1/accounts/{world.account.id}", key=world.secret).status_code == 404
    assert find_account_id(application_id=world.application.id, kind="email", value=EMAIL) is None
    assert list_active_sessions(world.account.id) == []
    assert call("get", "/v1/me", bearer=world.pair.access_token).status_code == 401
    assert not OtpChallenge.objects.filter(value=EMAIL).exists()
    events = find_events(account_id=world.account.id)
    assert events and all(e.ip_address is None and e.target_fingerprint == "" for e in events)
    assert find_events(event=AuditEvents.ACCOUNT_ERASED, account_id=world.account.id)


def test_exporting_an_account_returns_what_is_held_and_is_audited():
    world = make_world()
    record_event(
        AuditEvents.LOGIN_SUCCEEDED,
        account_id=world.account.id,
        application_id=world.application.id,
        ip_address=IP,
    )

    response = call("get", f"/v1/accounts/{world.account.id}/export", key=world.secret)

    assert response.status_code == 200
    body = response.json()
    assert body["account"]["id"] == str(world.account.id)
    assert [identity["value"] for identity in body["identities"]] == [EMAIL]
    assert body["roles"] == ["editor"] and len(body["active_sessions"]) == 1
    assert [
        event["ip_address"] for event in body["audit_events"] if event["event"] == "login.succeeded"
    ] == [IP]
    assert find_events(event=AuditEvents.ACCOUNT_EXPORTED, account_id=world.account.id)


def test_another_applications_key_cannot_reach_the_account():
    world = make_world("shop")
    stranger = make_world("blog")

    for method, path in endpoints(world.account):
        assert call(method, path, key=stranger.secret).status_code == 404

    assert (
        call("get", f"/v1/accounts/{world.account.id}", key=world.secret).json()["status"]
        == "active"
    )
