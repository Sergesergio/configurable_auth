from dataclasses import dataclass

from django.db import transaction

from apps.accounts.public import create_account, get_account
from apps.authentication.application.otp import verify_otp
from apps.authentication.application.rate_limiting import enforce_verify_limit
from apps.authentication.domain.exceptions import OtpInvalid
from apps.authentication.domain.models import OtpChallenge
from apps.identities.public import add_verified_identity, find_account_id
from apps.tokens.public import TokenPair, start_session_tokens

ACTIVE_ACCOUNT = "active"


@dataclass(frozen=True)
class SignedIn:
    account_id: str
    tokens: TokenPair


def complete_registration(
    *, application_id, kind: str, value: str, code: str, client_ip: str, user_agent: str = ""
) -> SignedIn:
    """Check a registration code, then create the account, its verified identity and a session.

    The code is checked (and consumed) in its own transaction first, so wrong guesses are always
    counted. Everything created afterwards happens in a single transaction.
    """
    enforce_verify_limit(client_ip=client_ip)
    verified = verify_otp(
        application_id=application_id,
        kind=kind,
        value=value,
        purpose=OtpChallenge.Purpose.REGISTRATION,
        code=code,
    )
    with transaction.atomic():
        account = create_account(application_id=application_id)
        add_verified_identity(account_id=account.id, kind=verified.kind, value=verified.value)
        tokens = start_session_tokens(account_id=account.id, user_agent=user_agent)
    return SignedIn(account_id=str(account.id), tokens=tokens)


def complete_login(
    *, application_id, kind: str, value: str, code: str, client_ip: str, user_agent: str = ""
) -> SignedIn:
    """Check a login code and open a session. Login never creates an account."""
    enforce_verify_limit(client_ip=client_ip)
    verified = verify_otp(
        application_id=application_id,
        kind=kind,
        value=value,
        purpose=OtpChallenge.Purpose.LOGIN,
        code=code,
    )
    account_id = find_account_id(
        application_id=application_id, kind=verified.kind, value=verified.value
    )
    if account_id is None or get_account(account_id).status != ACTIVE_ACCOUNT:
        raise OtpInvalid()
    tokens = start_session_tokens(account_id=account_id, user_agent=user_agent)
    return SignedIn(account_id=str(account_id), tokens=tokens)


def complete_link_identity(
    *, application_id, account_id, kind: str, value: str, code: str, client_ip: str
):
    """Check a link code, then attach the verified identity to the signed-in account."""
    enforce_verify_limit(client_ip=client_ip)
    verified = verify_otp(
        application_id=application_id,
        kind=kind,
        value=value,
        purpose=OtpChallenge.Purpose.LINK_IDENTITY,
        code=code,
    )
    with transaction.atomic():
        return add_verified_identity(
            account_id=account_id, kind=verified.kind, value=verified.value
        )
