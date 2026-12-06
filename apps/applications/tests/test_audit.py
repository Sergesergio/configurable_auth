import pytest
from django.urls import reverse

from apps.applications.public import ApiKeyKind, create_api_key, register_application
from apps.audit.public import AuditEvents, find_events

pytestmark = pytest.mark.django_db


def test_creating_an_api_key_in_the_admin_is_audited(admin_client):
    application = register_application(name="Shop", slug="shop")

    admin_client.post(
        reverse("admin:applications_apikey_add"),
        {
            "application": str(application.id),
            "kind": "secret",
            "name": "backend",
            "expires_at_0": "",
            "expires_at_1": "",
            "_save": "Save",
        },
        follow=True,
    )

    [event] = find_events(event=AuditEvents.API_KEY_CREATED, application_id=application.id)
    assert event.actor.startswith("operator:")
    assert event.metadata["kind"] == "secret" and event.metadata["key_prefix"]


def test_revoking_an_api_key_in_the_admin_is_audited(admin_client):
    application = register_application(name="Shop", slug="shop")
    created = create_api_key(application_id=application.id, kind=ApiKeyKind.SECRET, name="backend")

    admin_client.post(
        reverse("admin:applications_apikey_change", args=[created.api_key.id]),
        {
            "name": "backend",
            "expires_at_0": "",
            "expires_at_1": "",
            "revoked_at_0": "2030-01-01",
            "revoked_at_1": "00:00:00",
            "_save": "Save",
        },
        follow=True,
    )

    [event] = find_events(event=AuditEvents.API_KEY_REVOKED, application_id=application.id)
    assert event.actor.startswith("operator:")
