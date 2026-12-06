import pytest

from apps.audit.public import AuditEvents, find_events
from apps.tokens.public import (
    InvalidRefreshToken,
    refresh_tokens,
    revoke_by_refresh_token,
    start_session_tokens,
)
from apps.tokens.tests.helpers import make_account

pytestmark = pytest.mark.django_db


def test_refresh_token_reuse_is_audited_as_a_failure_and_the_revocation_too():
    account = make_account()
    first = start_session_tokens(account_id=account.id)
    refresh_tokens(first.refresh_token)

    with pytest.raises(InvalidRefreshToken):
        refresh_tokens(first.refresh_token)

    [reuse] = find_events(event=AuditEvents.REFRESH_REUSE_DETECTED, account_id=account.id)
    assert reuse.outcome == "failure" and str(reuse.session_id) == first.session_id
    revoked = find_events(event=AuditEvents.SESSION_REVOKED, account_id=account.id)
    assert [event.metadata["reason"] for event in revoked] == ["reuse_detected"]


def test_signing_out_is_attributed_to_the_account():
    account = make_account()
    pair = start_session_tokens(account_id=account.id)

    revoke_by_refresh_token(pair.refresh_token)

    [event] = find_events(event=AuditEvents.SESSION_REVOKED, account_id=account.id)
    assert event.actor == f"account:{account.id}" and event.metadata == {"reason": "logout"}
