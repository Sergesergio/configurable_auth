from dataclasses import dataclass

from django.db import transaction

from apps.accounts.public import create_account, get_account
from apps.applications.public import get_active_application
from apps.audit.public import AuditEvents, record_event
from apps.authentication.application.methods import get_method
from apps.authentication.application.rate_limiting import enforce_verify_limit
from apps.authentication.domain.exceptions import ProofInvalid
from apps.authentication.domain.methods import VerifiedIdentity
from apps.authentication.domain.models import OtpChallenge
from apps.identities.public import (
    IdentityAlreadyExists,
    InvalidIdentityValue,
    add_verified_identity,
    find_account_id,
    normalize_identity_value,
)
from apps.tokens.public import TokenPair, start_session_tokens

ACTIVE_ACCOUNT = "active"


@dataclass(frozen=True)
class SignedIn:
    account_id: str
    tokens: TokenPair


def _verify(*, application_id, kind: str, value: str, purpose, proof: str) -> VerifiedIdentity:
    """Ask the sign-in method for this kind of identity to check the proof."""
    application = get_active_application(application_id)
    return get_method(kind).verify(
        application=application, value=value, purpose=purpose, proof=proof
    )


def _normalized(kind: str, value: str) -> tuple[str, str]:
    try:
        return normalize_identity_value(kind, value)
    except InvalidIdentityValue:
        return kind, value


def _record_failure(
    event, reason, *, application_id, kind, value, client_ip, account_id=None
) -> None:
    """Audit a failed attempt. The email or phone is fingerprinted, never stored."""
    kind, value = _normalized(kind, value)
    record_event(
        event,
        outcome="failure",
        actor=f"account:{account_id}" if account_id else "",
        application_id=application_id,
        account_id=account_id,
        target_kind=kind,
        target_value=value,
        ip_address=client_ip,
        metadata={"reason": reason},
    )


def complete_registration(
    *, application_id, kind: str, value: str, code: str, client_ip: str, user_agent: str = ""
) -> SignedIn:
    """Check the proof, then create the account, its verified identity and a session.

    The proof is checked (and consumed) in its own transaction first, so wrong guesses are always
    counted. Everything created afterwards happens in a single transaction.
    """
    enforce_verify_limit(client_ip=client_ip)
    failure = {
        "application_id": application_id,
        "kind": kind,
        "value": value,
        "client_ip": client_ip,
    }
    try:
        verified = _verify(
            application_id=application_id,
            kind=kind,
            value=value,
            purpose=OtpChallenge.Purpose.REGISTRATION,
            proof=code,
        )
    except ProofInvalid:
        _record_failure(AuditEvents.REGISTRATION_FAILED, "invalid_code", **failure)
        raise
    try:
        with transaction.atomic():
            account = create_account(application_id=application_id)
            add_verified_identity(account_id=account.id, kind=verified.kind, value=verified.value)
            tokens = start_session_tokens(account_id=account.id, user_agent=user_agent)
    except IdentityAlreadyExists:
        _record_failure(AuditEvents.REGISTRATION_FAILED, "identity_exists", **failure)
        raise
    record_event(
        AuditEvents.REGISTRATION_COMPLETED,
        actor=f"account:{account.id}",
        application_id=application_id,
        account_id=account.id,
        session_id=tokens.session_id,
        target_kind=verified.kind,
        target_value=verified.value,
        ip_address=client_ip,
    )
    return SignedIn(account_id=str(account.id), tokens=tokens)


def complete_login(
    *, application_id, kind: str, value: str, code: str, client_ip: str, user_agent: str = ""
) -> SignedIn:
    """Check the proof and open a session. Login never creates an account."""
    enforce_verify_limit(client_ip=client_ip)
    failure = {
        "application_id": application_id,
        "kind": kind,
        "value": value,
        "client_ip": client_ip,
    }
    try:
        verified = _verify(
            application_id=application_id,
            kind=kind,
            value=value,
            purpose=OtpChallenge.Purpose.LOGIN,
            proof=code,
        )
    except ProofInvalid:
        _record_failure(AuditEvents.LOGIN_FAILED, "invalid_code", **failure)
        raise
    account_id = find_account_id(
        application_id=application_id, kind=verified.kind, value=verified.value
    )
    reason = None
    if account_id is None:
        reason = "no_account"
    elif get_account(account_id).status != ACTIVE_ACCOUNT:
        reason = "account_disabled"
    if reason:
        _record_failure(AuditEvents.LOGIN_FAILED, reason, account_id=account_id, **failure)
        raise ProofInvalid()
    tokens = start_session_tokens(account_id=account_id, user_agent=user_agent)
    record_event(
        AuditEvents.LOGIN_SUCCEEDED,
        actor=f"account:{account_id}",
        application_id=application_id,
        account_id=account_id,
        session_id=tokens.session_id,
        target_kind=verified.kind,
        target_value=verified.value,
        ip_address=client_ip,
    )
    return SignedIn(account_id=str(account_id), tokens=tokens)


def complete_link_identity(
    *, application_id, account_id, kind: str, value: str, code: str, client_ip: str
):
    """Check the proof, then attach the verified identity to the signed-in account."""
    enforce_verify_limit(client_ip=client_ip)
    failure = {
        "application_id": application_id,
        "kind": kind,
        "value": value,
        "client_ip": client_ip,
        "account_id": account_id,
    }
    try:
        verified = _verify(
            application_id=application_id,
            kind=kind,
            value=value,
            purpose=OtpChallenge.Purpose.LINK_IDENTITY,
            proof=code,
        )
    except ProofInvalid:
        _record_failure(AuditEvents.IDENTITY_LINK_FAILED, "invalid_code", **failure)
        raise
    try:
        with transaction.atomic():
            identity = add_verified_identity(
                account_id=account_id, kind=verified.kind, value=verified.value
            )
    except IdentityAlreadyExists:
        _record_failure(AuditEvents.IDENTITY_LINK_FAILED, "identity_exists", **failure)
        raise
    record_event(
        AuditEvents.IDENTITY_LINKED,
        actor=f"account:{account_id}",
        application_id=application_id,
        account_id=account_id,
        target_kind=verified.kind,
        target_value=verified.value,
        ip_address=client_ip,
    )
    return identity
