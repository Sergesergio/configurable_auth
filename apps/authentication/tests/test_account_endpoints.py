import re
import uuid

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from rest_framework.test import APIClient

from apps.accounts.public import create_account
from apps.applications.public import ApiKeyKind, create_api_key, register_application
from apps.authentication.application.otp_request import deliver_requested_otp
from apps.authentication.public import OtpPurpose, issue_otp
from apps.authentication.tasks import deliver_requested_otp_task
from apps.identities.public import add_verified_identity, find_account_id
from apps.sessions.public import revoke_session
from apps.tokens.public import start_session_tokens

pytestmark = pytest.mark.django_db

IP = "203.0.113.10"
ME = "/v1/me"
LINK_OTP = "/v1/identities/link/otp"
LINK_VERIFY = "/v1/identities/link/verify"
SESSIONS = "/v1/sessions"


@pytest.fixture(autouse=True)
def prepared(settings):
    settings.OTP_RESEND_COOLDOWN_SECONDS = 0
    key = ec.generate_private_key(ec.SECP256R1())
    settings.JWT_PRIVATE_KEY_PEM = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    settings.JWT_KEY_ID = "test-key"
    settings.JWT_RETIRED_PUBLIC_JWKS = []


@pytest.fixture
def queued(monkeypatch):
    """Capture queued delivery tasks instead of sending them to the broker."""
    calls = []
    monkeypatch.setattr(deliver_requested_otp_task, "delay", lambda *args: calls.append(args))
    return calls


def make_app():
    return register_application(name="Shop", slug="shop")


def make_user(application, email=None):
    account = create_account(application_id=application.id)
    if email:
        add_verified_identity(account_id=account.id, kind="email", value=email)
    return account, start_session_tokens(account_id=account.id)


def bearer(pair):
    return {"HTTP_AUTHORIZATION": f"Bearer {pair.access_token}"}


def get(path, pair):
    return APIClient().get(path, **bearer(pair))


def post(path, pair, body):
    return APIClient().post(path, body, format="json", **bearer(pair))


def delete(path, pair):
    return APIClient().delete(path, **bearer(pair))


def send_code(application, purpose, mailoutbox, value):
    issue_otp(
        application_id=application.id, kind="email", value=value, purpose=purpose, client_ip=IP
    )
    return re.search(r"\b(\d{6})\b", mailoutbox[-1].body).group(1)


def test_me_requires_a_bearer_token():
    response = APIClient().get(ME)

    assert response.status_code == 401
    assert "Bearer" in response["WWW-Authenticate"]


def test_me_returns_the_account_and_its_identities():
    application = make_app()
    account, pair = make_user(application, email="ada@example.com")

    response = get(ME, pair)

    assert response.status_code == 200
    body = response.json()
    assert body["account_id"] == str(account.id)
    assert body["application_id"] == str(application.id)
    assert body["session_id"] == pair.session_id
    assert [identity["value"] for identity in body["identities"]] == ["ada@example.com"]
    assert body["identities"][0]["verified_at"] is not None


def test_a_revoked_session_stops_working_at_once():
    _, pair = make_user(make_app())
    assert get(ME, pair).status_code == 200

    revoke_session(pair.session_id)

    assert get(ME, pair).status_code == 401


def test_invalid_and_expired_tokens_are_rejected(settings):
    for header in ("Bearer garbage", "Bearer", "Token abc", "Bearer a b"):
        assert APIClient().get(ME, HTTP_AUTHORIZATION=header).status_code == 401
    settings.JWT_ACCESS_TTL_SECONDS = -5
    _, expired = make_user(make_app())

    assert get(ME, expired).status_code == 401


def test_an_api_key_alone_cannot_call_account_endpoints():
    application = make_app()
    key = create_api_key(
        application_id=application.id, kind=ApiKeyKind.PUBLISHABLE, name="browser"
    ).key

    assert APIClient().get(ME, HTTP_X_API_KEY=key).status_code == 401


def test_linking_requires_a_bearer_token():
    body = {"kind": "email", "value": "a@example.com"}

    assert APIClient().post(LINK_OTP, body, format="json").status_code == 401
    assert (
        APIClient().post(LINK_VERIFY, {**body, "code": "123456"}, format="json").status_code == 401
    )


def test_requesting_a_link_code_answers_202_whether_or_not_the_identity_exists(queued):
    application = make_app()
    _, pair = make_user(application)
    make_user(application, email="taken@example.com")

    fresh = post(LINK_OTP, pair, {"kind": "email", "value": "new@example.com"})
    taken = post(LINK_OTP, pair, {"kind": "email", "value": "taken@example.com"})

    assert fresh.status_code == taken.status_code == 202
    assert fresh.json() == taken.json()
    assert len(queued) == 2
    assert {call[3] for call in queued} == {"link_identity"}


def test_a_link_code_is_only_sent_for_identities_that_do_not_exist_yet(mailoutbox):
    application = make_app()
    make_user(application, email="taken@example.com")
    arguments = {"application_id": application.id, "kind": "email", "purpose": "link_identity"}

    deliver_requested_otp(value="taken@example.com", **arguments)
    assert mailoutbox == []

    deliver_requested_otp(value="new@example.com", **arguments)
    assert len(mailoutbox) == 1
    assert mailoutbox[0].to == ["new@example.com"]


def test_verifying_a_code_links_the_identity_to_the_signed_in_account(mailoutbox):
    application = make_app()
    account, pair = make_user(application, email="ada@example.com")
    code = send_code(application, OtpPurpose.LINK_IDENTITY, mailoutbox, "ada.work@example.com")

    response = post(
        LINK_VERIFY, pair, {"kind": "email", "value": "ada.work@example.com", "code": code}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["kind"] == "email" and body["value"] == "ada.work@example.com"
    assert body["verified_at"]
    identities = get(ME, pair).json()["identities"]
    assert {identity["value"] for identity in identities} == {
        "ada@example.com",
        "ada.work@example.com",
    }
    found = find_account_id(
        application_id=application.id, kind="email", value="ada.work@example.com"
    )
    assert str(found) == str(account.id)


def test_linking_an_identity_that_belongs_to_someone_else_conflicts(mailoutbox):
    application = make_app()
    _, pair = make_user(application, email="ada@example.com")
    make_user(application, email="taken@example.com")
    code = send_code(application, OtpPurpose.LINK_IDENTITY, mailoutbox, "taken@example.com")

    response = post(
        LINK_VERIFY, pair, {"kind": "email", "value": "taken@example.com", "code": code}
    )

    assert response.status_code == 409


def test_a_wrong_link_code_is_rejected(mailoutbox):
    application = make_app()
    _, pair = make_user(application)
    code = send_code(application, OtpPurpose.LINK_IDENTITY, mailoutbox, "new@example.com")
    wrong = "000000" if code != "000000" else "111111"

    response = post(LINK_VERIFY, pair, {"kind": "email", "value": "new@example.com", "code": wrong})

    assert response.status_code == 400


def test_listing_sessions_marks_the_current_one():
    account, first = make_user(make_app())
    start_session_tokens(account_id=account.id)

    response = get(SESSIONS, first)

    assert response.status_code == 200
    sessions = response.json()["sessions"]
    assert len(sessions) == 2
    assert [session["id"] for session in sessions if session["current"]] == [first.session_id]


def test_revoking_another_session_ends_only_that_session():
    account, first = make_user(make_app())
    second = start_session_tokens(account_id=account.id)

    assert delete(f"{SESSIONS}/{second.session_id}", first).status_code == 204

    assert get(ME, second).status_code == 401
    assert get(ME, first).status_code == 200


def test_revoking_the_current_session_works_like_a_sign_out():
    _, pair = make_user(make_app())

    assert delete(f"{SESSIONS}/{pair.session_id}", pair).status_code == 204

    assert get(ME, pair).status_code == 401


def test_one_account_cannot_revoke_anothers_session():
    application = make_app()
    _, mine = make_user(application)
    _, theirs = make_user(application)

    assert delete(f"{SESSIONS}/{theirs.session_id}", mine).status_code == 404

    assert get(ME, theirs).status_code == 200


def test_unknown_session_ids_are_not_found():
    _, pair = make_user(make_app())

    assert delete(f"{SESSIONS}/{uuid.uuid4()}", pair).status_code == 404


def test_browsers_can_preflight_bearer_requests():
    response = APIClient().options(
        ME,
        HTTP_ORIGIN="https://app.example.com",
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="DELETE",
        HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization",
    )

    assert response.status_code == 204
    assert "Authorization" in response["Access-Control-Allow-Headers"]
    assert "DELETE" in response["Access-Control-Allow-Methods"]
