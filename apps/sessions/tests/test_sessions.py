import uuid

import pytest

from apps.accounts.public import create_account
from apps.applications.public import register_application
from apps.sessions.public import (
    SessionNotActive,
    SessionRevokeReason,
    create_session,
    get_active_session,
    list_active_sessions,
    revoke_session,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def account():
    application = register_application(name="Shop", slug="shop")
    return create_account(application_id=application.id)


def test_a_session_belongs_to_the_accounts_application(account):
    session = create_session(account_id=account.id, user_agent="Firefox/130")

    assert session.application_id == account.application_id
    assert session.account_id == account.id
    assert get_active_session(session.id) == session


def test_revoked_unknown_and_malformed_sessions_are_not_active(account):
    session = create_session(account_id=account.id)
    revoke_session(session.id)

    for session_id in (session.id, uuid.uuid4(), "not-a-uuid"):
        with pytest.raises(SessionNotActive):
            get_active_session(session_id)


def test_revoking_records_the_reason_once(account):
    session = create_session(account_id=account.id)
    revoke_session(session.id, reason=SessionRevokeReason.REUSE_DETECTED)
    revoke_session(session.id, reason=SessionRevokeReason.LOGOUT)

    session.refresh_from_db()
    assert session.revoked_at is not None
    assert session.revoked_reason == "reuse_detected"


def test_only_active_sessions_are_listed_newest_first(account):
    first = create_session(account_id=account.id)
    second = create_session(account_id=account.id)
    third = create_session(account_id=account.id)
    revoke_session(second.id)

    assert [session.id for session in list_active_sessions(account.id)] == [third.id, first.id]
