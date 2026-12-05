import uuid

import pytest

from apps.sessions.public import SessionNotActive, get_active_session, revoke_session
from apps.tokens.domain.models import RefreshToken
from apps.tokens.domain.refresh import hash_refresh_token
from apps.tokens.public import (
    InvalidAccessToken,
    InvalidRefreshToken,
    authenticate_access_token,
    refresh_tokens,
    revoke_by_refresh_token,
    start_session_tokens,
    verify_access_token,
)
from apps.tokens.tests.helpers import make_account

pytestmark = pytest.mark.django_db


def session_of(pair):
    return (
        RefreshToken.objects.select_related("session")
        .filter(session_id=pair.session_id)
        .first()
        .session
    )


def test_starting_a_session_returns_a_working_pair_and_stores_only_a_hash():
    account = make_account()

    pair = start_session_tokens(account_id=account.id, user_agent="Firefox")

    claims = verify_access_token(pair.access_token)
    assert claims.account_id == str(account.id)
    assert claims.session_id == pair.session_id
    assert pair.refresh_token.startswith("rt_") and len(pair.refresh_token) >= 40
    stored = RefreshToken.objects.get(session_id=pair.session_id)
    assert stored.token_hash == hash_refresh_token(pair.refresh_token)
    assert pair.refresh_token not in stored.token_hash
    assert stored.used_at is None


def test_refreshing_rotates_the_token_and_keeps_the_session():
    first = start_session_tokens(account_id=make_account().id)

    second = refresh_tokens(first.refresh_token)

    assert second.session_id == first.session_id
    assert second.refresh_token != first.refresh_token
    assert second.access_token != first.access_token
    consumed = RefreshToken.objects.get(token_hash=hash_refresh_token(first.refresh_token))
    assert consumed.used_at is not None


def test_a_chain_of_refreshes_keeps_working():
    pair = start_session_tokens(account_id=make_account().id)

    for _ in range(3):
        newer = refresh_tokens(pair.refresh_token)
        assert newer.session_id == pair.session_id
        pair = newer

    assert get_active_session(pair.session_id)


def test_reusing_a_consumed_token_revokes_the_whole_session():
    first = start_session_tokens(account_id=make_account().id)
    second = refresh_tokens(first.refresh_token)

    with pytest.raises(InvalidRefreshToken):
        refresh_tokens(first.refresh_token)

    with pytest.raises(InvalidRefreshToken):
        refresh_tokens(second.refresh_token)
    with pytest.raises(InvalidAccessToken):
        authenticate_access_token(second.access_token)
    with pytest.raises(SessionNotActive):
        get_active_session(first.session_id)
    assert session_of(first).revoked_reason == "reuse_detected"


def test_an_expired_refresh_token_is_rejected_without_ending_the_session(settings):
    settings.REFRESH_TOKEN_TTL_SECONDS = -1
    pair = start_session_tokens(account_id=make_account().id)

    with pytest.raises(InvalidRefreshToken):
        refresh_tokens(pair.refresh_token)

    assert get_active_session(pair.session_id)


def test_unknown_and_malformed_tokens_are_rejected():
    for raw in ("", "garbage", "rt_" + "x" * 43):
        with pytest.raises(InvalidRefreshToken):
            refresh_tokens(raw)


def test_a_token_cannot_be_used_for_another_application():
    account = make_account()
    pair = start_session_tokens(account_id=account.id)

    with pytest.raises(InvalidRefreshToken):
        refresh_tokens(pair.refresh_token, application_id=uuid.uuid4())

    assert refresh_tokens(pair.refresh_token, application_id=account.application_id)


def test_a_revoked_session_cannot_be_refreshed():
    pair = start_session_tokens(account_id=make_account().id)
    revoke_session(pair.session_id)

    with pytest.raises(InvalidRefreshToken):
        refresh_tokens(pair.refresh_token)


def test_signing_out_ends_the_session():
    pair = start_session_tokens(account_id=make_account().id)

    revoke_by_refresh_token(pair.refresh_token)

    with pytest.raises(SessionNotActive):
        get_active_session(pair.session_id)
    with pytest.raises(InvalidRefreshToken):
        refresh_tokens(pair.refresh_token)
    assert session_of(pair).revoked_reason == "logout"


def test_signing_out_with_an_unknown_token_or_another_application_does_nothing():
    pair = start_session_tokens(account_id=make_account().id)

    revoke_by_refresh_token("garbage")
    revoke_by_refresh_token(pair.refresh_token, application_id=uuid.uuid4())

    assert get_active_session(pair.session_id)


def test_every_refresh_token_is_unique():
    account = make_account()

    first = start_session_tokens(account_id=account.id)
    second = start_session_tokens(account_id=account.id)

    assert first.refresh_token != second.refresh_token
    assert first.session_id != second.session_id
