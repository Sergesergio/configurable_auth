import pytest

from apps.authorization.public import set_account_roles, upsert_role
from apps.tokens.public import refresh_tokens, start_session_tokens, verify_access_token
from apps.tokens.tests.helpers import make_account

pytestmark = pytest.mark.django_db


def test_an_account_without_roles_gets_empty_claims():
    pair = start_session_tokens(account_id=make_account().id)

    claims = verify_access_token(pair.access_token)

    assert claims.roles == () and claims.permissions == ()


def test_role_changes_reach_new_tokens_when_they_are_refreshed():
    account = make_account()
    first = start_session_tokens(account_id=account.id)
    upsert_role(application_id=account.application_id, name="editor", permissions=["posts.write"])
    set_account_roles(
        application_id=account.application_id, account_id=account.id, role_names=["editor"]
    )

    assert verify_access_token(first.access_token).roles == ()
    refreshed = refresh_tokens(first.refresh_token)
    claims = verify_access_token(refreshed.access_token)
    assert claims.roles == ("editor",) and claims.permissions == ("posts.write",)

    set_account_roles(application_id=account.application_id, account_id=account.id, role_names=[])
    assert verify_access_token(refresh_tokens(refreshed.refresh_token).access_token).roles == ()
