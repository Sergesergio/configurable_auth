import re

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from apps.accounts.public import create_account
from apps.applications.public import register_application
from apps.audit.public import AuditEvents, find_events
from apps.authentication.application.otp_request import request_otp
from apps.authentication.application.verification_flows import (
    complete_link_identity,
    complete_login,
    complete_registration,
)
from apps.authentication.domain.exceptions import OtpInvalid
from apps.authentication.public import OtpPurpose, issue_otp
from apps.authentication.tasks import deliver_requested_otp_task
from apps.identities.public import IdentityAlreadyExists, add_verified_identity

pytestmark = pytest.mark.django_db

EMAIL = "ada@example.com"
IP = "203.0.113.10"


@pytest.fixture(autouse=True)
def prepared(settings, monkeypatch):
    settings.OTP_RESEND_COOLDOWN_SECONDS = 0
    key = ec.generate_private_key(ec.SECP256R1())
    settings.JWT_PRIVATE_KEY_PEM = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    settings.JWT_KEY_ID = "test-key"
    settings.JWT_RETIRED_PUBLIC_JWKS = []
    monkeypatch.setattr(deliver_requested_otp_task, "delay", lambda *args: None)


def make_app():
    return register_application(name="Shop", slug="shop")


def send_code(application, purpose, mailoutbox, value=EMAIL):
    issue_otp(
        application_id=application.id, kind="email", value=value, purpose=purpose, client_ip=IP
    )
    return re.search(r"\b(\d{6})\b", mailoutbox[-1].body).group(1)


def wrong_code(code):
    return "000000" if code != "000000" else "111111"


def register(application, mailoutbox, value=EMAIL):
    code = send_code(application, OtpPurpose.REGISTRATION, mailoutbox, value)
    return complete_registration(
        application_id=application.id, kind="email", value=value, code=code, client_ip=IP
    )


def test_registration_is_audited_without_storing_the_email(mailoutbox):
    application = make_app()

    signed_in = register(application, mailoutbox)

    [event] = find_events(event=AuditEvents.REGISTRATION_COMPLETED, application_id=application.id)
    assert str(event.account_id) == signed_in.account_id
    assert str(event.session_id) == signed_in.tokens.session_id
    assert event.outcome == "success" and str(event.ip_address) == IP
    assert (
        event.target_kind == "email"
        and "@" not in event.target_fingerprint
        and len(event.target_fingerprint) == 64
    )
    assert EMAIL not in str(event.metadata) and event.actor == f"account:{signed_in.account_id}"


def test_a_wrong_registration_code_is_audited_as_a_failure(mailoutbox):
    application = make_app()
    code = send_code(application, OtpPurpose.REGISTRATION, mailoutbox)

    with pytest.raises(OtpInvalid):
        complete_registration(
            application_id=application.id,
            kind="email",
            value=EMAIL,
            code=wrong_code(code),
            client_ip=IP,
        )

    [event] = find_events(event=AuditEvents.REGISTRATION_FAILED, application_id=application.id)
    assert event.outcome == "failure" and event.metadata == {"reason": "invalid_code"}


def test_logins_are_audited_whether_they_succeed_or_fail(mailoutbox):
    application = make_app()
    registered = register(application, mailoutbox)
    code = send_code(application, OtpPurpose.LOGIN, mailoutbox)
    attempt = {"application_id": application.id, "kind": "email", "value": EMAIL, "client_ip": IP}

    with pytest.raises(OtpInvalid):
        complete_login(code=wrong_code(code), **attempt)
    signed_in = complete_login(code=code, **attempt)

    [failed] = find_events(event=AuditEvents.LOGIN_FAILED, application_id=application.id)
    [succeeded] = find_events(event=AuditEvents.LOGIN_SUCCEEDED, application_id=application.id)
    assert failed.outcome == "failure" and failed.metadata == {"reason": "invalid_code"}
    assert str(succeeded.account_id) == registered.account_id == signed_in.account_id
    assert str(succeeded.session_id) == signed_in.tokens.session_id


def test_linking_an_identity_is_audited_on_success_and_on_conflict(mailoutbox):
    application = make_app()
    account = create_account(application_id=application.id)
    taken = create_account(application_id=application.id)
    add_verified_identity(account_id=taken.id, kind="email", value="taken@example.com")
    link = {"application_id": application.id, "account_id": account.id, "kind": "email"}

    code = send_code(application, OtpPurpose.LINK_IDENTITY, mailoutbox, "work@example.com")
    complete_link_identity(value="work@example.com", code=code, client_ip=IP, **link)
    code = send_code(application, OtpPurpose.LINK_IDENTITY, mailoutbox, "taken@example.com")
    with pytest.raises(IdentityAlreadyExists):
        complete_link_identity(value="taken@example.com", code=code, client_ip=IP, **link)

    [linked] = find_events(event=AuditEvents.IDENTITY_LINKED, account_id=account.id)
    [failed] = find_events(event=AuditEvents.IDENTITY_LINK_FAILED, account_id=account.id)
    assert linked.outcome == "success"
    assert failed.outcome == "failure" and failed.metadata == {"reason": "identity_exists"}


def test_code_requests_are_audited_with_their_purpose():
    application = make_app()

    request_otp(
        application_id=application.id,
        kind="email",
        value="Ada@Example.com",
        purpose=OtpPurpose.LOGIN,
        client_ip=IP,
    )

    [event] = find_events(event=AuditEvents.OTP_REQUESTED, application_id=application.id)
    assert event.metadata == {"purpose": "login"} and event.target_kind == "email"
    assert "@" not in event.target_fingerprint and len(event.target_fingerprint) == 64
