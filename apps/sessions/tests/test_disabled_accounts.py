import pytest

from apps.accounts.public import create_account, set_account_status
from apps.applications.public import register_application
from apps.sessions.public import SessionNotActive, create_session, get_active_session

pytestmark = pytest.mark.django_db


def test_a_disabled_account_has_no_usable_session_until_it_is_enabled_again():
    application = register_application(name="Shop", slug="shop")
    account = create_account(application_id=application.id)
    session = create_session(account_id=account.id)
    arguments = {"application_id": application.id, "account_id": account.id}

    set_account_status(active=False, **arguments)
    with pytest.raises(SessionNotActive):
        get_active_session(session.id)

    set_account_status(active=True, **arguments)
    assert get_active_session(session.id)
