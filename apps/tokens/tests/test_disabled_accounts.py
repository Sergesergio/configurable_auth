import pytest

from apps.accounts.public import set_account_status
from apps.tokens.public import (
    InvalidAccessToken,
    InvalidRefreshToken,
    authenticate_access_token,
    refresh_tokens,
    start_session_tokens,
)
from apps.tokens.tests.helpers import make_account

pytestmark = pytest.mark.django_db


def test_disabling_an_account_ends_access_at_once_and_enabling_restores_it():
    account = make_account()
    pair = start_session_tokens(account_id=account.id)
    arguments = {"application_id": account.application_id, "account_id": account.id}

    set_account_status(active=False, **arguments)
    with pytest.raises(InvalidAccessToken):
        authenticate_access_token(pair.access_token)
    with pytest.raises(InvalidRefreshToken):
        refresh_tokens(pair.refresh_token)

    set_account_status(active=True, **arguments)
    assert authenticate_access_token(pair.access_token)
    assert refresh_tokens(pair.refresh_token)
