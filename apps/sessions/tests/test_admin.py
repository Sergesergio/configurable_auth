import pytest
from django.urls import reverse

from apps.accounts.public import create_account
from apps.applications.public import register_application
from apps.sessions.public import SessionNotActive, create_session, get_active_session

pytestmark = pytest.mark.django_db


def test_operators_can_revoke_sessions_in_the_admin(admin_client):
    application = register_application(name="Shop", slug="shop")
    account = create_account(application_id=application.id)
    session = create_session(account_id=account.id)

    response = admin_client.post(
        reverse("admin:auth_sessions_session_changelist"),
        {"action": "revoke_selected", "_selected_action": [str(session.id)]},
        follow=True,
    )

    assert response.status_code == 200
    with pytest.raises(SessionNotActive):
        get_active_session(session.id)
