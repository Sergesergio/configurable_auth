import uuid

import jwt
import pytest

from apps.sessions.public import SessionNotActive, revoke_session
from apps.tokens.public import (
    InvalidAccessToken,
    authenticate_access_token,
    issue_access_token,
    verify_access_token,
)
from apps.tokens.tests.helpers import forged_payload, make_session, new_key

pytestmark = pytest.mark.django_db


def test_an_issued_token_carries_the_expected_header_and_claims(signing_key, settings):
    session = make_session()

    issued = issue_access_token(session_id=session.id)

    header = jwt.get_unverified_header(issued.token)
    assert header["alg"] == "ES256" and header["kid"] == "test-key"
    claims = jwt.decode(
        issued.token,
        signing_key.public_key(),
        algorithms=["ES256"],
        audience=str(session.application_id),
        issuer=settings.JWT_ISSUER,
    )
    assert claims["sub"] == str(session.account_id)
    assert claims["sid"] == str(session.id)
    assert claims["exp"] - claims["iat"] == settings.JWT_ACCESS_TTL_SECONDS
    uuid.UUID(claims["jti"])


def test_a_token_round_trips_through_verification():
    session = make_session()
    issued = issue_access_token(session_id=session.id)

    claims = verify_access_token(issued.token)

    assert claims.account_id == str(session.account_id)
    assert claims.application_id == str(session.application_id)
    assert claims.session_id == str(session.id)
    assert claims.expires_at > claims.issued_at


def test_a_token_is_bound_to_its_application():
    session = make_session()
    issued = issue_access_token(session_id=session.id)

    assert verify_access_token(issued.token, application_id=session.application_id)
    with pytest.raises(InvalidAccessToken):
        verify_access_token(issued.token, application_id=uuid.uuid4())


def test_an_expired_token_is_rejected(settings):
    settings.JWT_ACCESS_TTL_SECONDS = -5
    session = make_session()
    issued = issue_access_token(session_id=session.id)

    with pytest.raises(InvalidAccessToken):
        verify_access_token(issued.token)


def test_a_tampered_token_is_rejected():
    session = make_session()
    head, payload, signature = issue_access_token(session_id=session.id).token.split(".")
    changed = ("A" if signature[0] != "A" else "B") + signature[1:]

    with pytest.raises(InvalidAccessToken):
        verify_access_token(".".join([head, payload, changed]))


def test_a_token_signed_with_another_key_is_rejected(settings):
    token = jwt.encode(
        forged_payload(settings), new_key(), algorithm="ES256", headers={"kid": "test-key"}
    )

    with pytest.raises(InvalidAccessToken):
        verify_access_token(token)


def test_other_algorithms_are_rejected(settings):
    payload = forged_payload(settings)
    forged = [
        jwt.encode(payload, "x" * 48, algorithm="HS256", headers={"kid": "test-key"}),
        jwt.encode(payload, None, algorithm="none", headers={"kid": "test-key"}),
    ]

    for token in forged:
        with pytest.raises(InvalidAccessToken):
            verify_access_token(token)


def test_revocation_is_immediate_for_our_api_but_not_for_offline_verifiers():
    session = make_session()
    issued = issue_access_token(session_id=session.id)
    revoke_session(session.id)

    assert verify_access_token(issued.token).session_id == str(session.id)
    with pytest.raises(InvalidAccessToken):
        authenticate_access_token(issued.token)


def test_no_token_is_issued_for_a_revoked_session():
    session = make_session()
    revoke_session(session.id)

    with pytest.raises(SessionNotActive):
        issue_access_token(session_id=session.id)
