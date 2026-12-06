import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db

ADMIN_PAGES = [
    "admin:operators_operator_changelist",
    "admin:operators_operator_add",
    "admin:applications_application_changelist",
    "admin:applications_application_add",
    "admin:accounts_account_changelist",
    "admin:accounts_account_add",
    "admin:identities_identity_changelist",
    "admin:applications_apikey_changelist",
    "admin:applications_apikey_add",
    "admin:auth_sessions_session_changelist",
    "admin:audit_auditevent_changelist",
    "admin:authorization_role_changelist",
    "admin:authorization_role_add",
    "admin:authorization_roleassignment_changelist",
]


@pytest.mark.parametrize("url_name", ADMIN_PAGES)
def test_admin_page_renders(admin_client, url_name):
    assert admin_client.get(reverse(url_name)).status_code == 200
