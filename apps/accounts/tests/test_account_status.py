import pytest
from django.urls import reverse

from apps.accounts.public import (
    AccountNotFound,
    create_account,
    delete_account,
    get_account,
    set_account_status,
)
from apps.applications.public import register_application
from apps.audit.public import AuditEvents, find_events, record_event

pytestmark = pytest.mark.django_db


def make_account(slug="shop"):
    application = register_application(name=slug.title(), slug=slug)
    return create_account(application_id=application.id)


def test_an_account_can_be_disabled_and_enabled_with_each_change_audited_once():
    account = make_account()
    arguments = {
        "application_id": account.application_id,
        "account_id": account.id,
        "actor": "operator:1",
    }

    assert set_account_status(active=False, **arguments).status == "disabled"
    set_account_status(active=False, **arguments)  # no change, so no second event
    assert get_account(account.id).status == "disabled"
    assert set_account_status(active=True, **arguments).status == "active"

    assert len(find_events(event=AuditEvents.ACCOUNT_DISABLED, account_id=account.id)) == 1
    assert len(find_events(event=AuditEvents.ACCOUNT_ENABLED, account_id=account.id)) == 1


def test_only_accounts_of_the_calling_application_can_be_changed():
    account = make_account("shop")
    other = register_application(name="Blog", slug="blog")

    with pytest.raises(AccountNotFound):
        set_account_status(application_id=other.id, account_id=account.id, active=False)
    with pytest.raises(AccountNotFound):
        delete_account(application_id=other.id, account_id=account.id)

    assert get_account(account.id).status == "active"


def test_operators_can_disable_accounts_in_the_admin(admin_client):
    account = make_account()

    admin_client.post(
        reverse("admin:accounts_account_changelist"),
        {"action": "disable_selected", "_selected_action": [str(account.id)]},
        follow=True,
    )

    assert get_account(account.id).status == "disabled"
    [event] = find_events(event=AuditEvents.ACCOUNT_DISABLED, account_id=account.id)
    assert event.actor.startswith("operator:")


def test_deleting_an_account_in_the_admin_scrubs_its_audit_trail(admin_client):
    account = make_account()
    record_event(
        "test.event",
        account_id=account.id,
        ip_address="203.0.113.1",
        target_kind="email",
        target_value="ada@example.com",
    )

    admin_client.post(
        reverse("admin:accounts_account_delete", args=[account.id]), {"post": "yes"}, follow=True
    )

    with pytest.raises(AccountNotFound):
        get_account(account.id)
    events = find_events(account_id=account.id)
    assert events and all(e.ip_address is None and e.target_fingerprint == "" for e in events)
    assert find_events(event=AuditEvents.ACCOUNT_ERASED, account_id=account.id)
