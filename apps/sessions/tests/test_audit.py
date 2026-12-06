import pytest

from apps.accounts.public import create_account
from apps.applications.public import register_application
from apps.audit.public import AuditEvents, find_events
from apps.sessions.public import SessionRevokeReason, create_session, revoke_session

pytestmark = pytest.mark.django_db


@pytest.fixture
def account():
    application = register_application(name="Shop", slug="shop")
    return create_account(application_id=application.id)


def test_revoking_a_session_is_audited_once_with_its_actor_and_reason(account):
    session = create_session(account_id=account.id)

    revoke_session(session.id, reason=SessionRevokeReason.ADMIN, actor="operator:7")
    revoke_session(session.id, reason=SessionRevokeReason.LOGOUT)

    [event] = find_events(event=AuditEvents.SESSION_REVOKED, account_id=account.id)
    assert event.actor == "operator:7"
    assert event.metadata == {"reason": "admin"}
    assert str(event.session_id) == str(session.id)
    assert event.application_id == account.application_id


def test_a_revocation_without_an_actor_is_attributed_to_the_system(account):
    session = create_session(account_id=account.id)

    revoke_session(session.id)

    [event] = find_events(event=AuditEvents.SESSION_REVOKED, account_id=account.id)
    assert event.actor == "system" and event.metadata == {"reason": "logout"}
