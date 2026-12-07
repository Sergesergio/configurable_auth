import uuid
from datetime import timedelta

import pytest
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.audit.application.retention import purge_old_events
from apps.audit.domain.fingerprint import target_fingerprint
from apps.audit.domain.models import AuditEvent
from apps.audit.public import AuditEvents, find_events, record_event

pytestmark = pytest.mark.django_db


def test_an_event_is_stored_with_a_fingerprint_instead_of_the_raw_target():
    application = uuid.uuid4()

    record_event(
        AuditEvents.LOGIN_FAILED,
        outcome="failure",
        application_id=application,
        target_kind="email",
        target_value="Ada@Example.com",
        ip_address="203.0.113.7",
        metadata={"reason": "invalid_code"},
    )

    [event] = find_events(application_id=application)
    assert event.event == "login.failed" and event.outcome == "failure"
    assert event.target_fingerprint == target_fingerprint(application, "email", "ada@example.com")
    assert (
        "@" not in event.target_fingerprint
        and len(event.target_fingerprint) == 64
        and "example" not in event.target_fingerprint
    )
    assert str(event.ip_address) == "203.0.113.7"
    assert event.metadata == {"reason": "invalid_code"}


def test_fingerprints_are_stable_but_differ_by_application_kind_and_value():
    application, other = uuid.uuid4(), uuid.uuid4()
    base = target_fingerprint(application, "email", "ada@example.com")

    assert base == target_fingerprint(application, "email", " ADA@example.com ")
    assert len(base) == 64
    assert base != target_fingerprint(other, "email", "ada@example.com")
    assert base != target_fingerprint(application, "phone", "ada@example.com")
    assert base != target_fingerprint(application, "email", "bob@example.com")


def test_metadata_is_flattened_and_trimmed():
    record_event(
        "test.event",
        metadata={
            "text": "x" * 500,
            "number": 7,
            "flag": True,
            "nested": {"a": 1},
            "listed": [1, 2],
            **{f"extra{i}": i for i in range(20)},
        },
    )

    [event] = find_events(event="test.event")
    assert len(event.metadata["text"]) == 200
    assert event.metadata["number"] == 7 and event.metadata["flag"] is True
    assert "nested" not in event.metadata and "listed" not in event.metadata
    assert len(event.metadata) <= 10


def test_an_invalid_ip_address_is_stored_as_empty():
    record_event("test.event", ip_address="not-an-ip")

    [event] = find_events(event="test.event")
    assert event.ip_address is None


def test_recording_never_raises_and_leaves_the_callers_transaction_usable(monkeypatch):
    def boom(self, *args, **kwargs):
        raise RuntimeError("database trouble")

    with transaction.atomic():
        with monkeypatch.context() as patched:
            patched.setattr(AuditEvent, "save", boom)
            record_event("test.lost")
        record_event("test.kept")

    assert find_events(event="test.lost") == []
    assert len(find_events(event="test.kept")) == 1


def test_old_events_are_purged_and_recent_ones_kept(settings):
    settings.AUDIT_RETENTION_DAYS = 30
    record_event("test.old")
    record_event("test.recent")
    AuditEvent.objects.filter(event="test.old").update(
        created_at=timezone.now() - timedelta(days=31)
    )

    assert purge_old_events() == 1

    assert [event.event for event in find_events()] == ["test.recent"]


def test_events_can_be_found_by_event_account_and_application():
    account, application = uuid.uuid4(), uuid.uuid4()
    record_event("test.one", account_id=account, application_id=application)
    record_event("test.two", account_id=account)
    record_event("test.one", application_id=uuid.uuid4())

    assert len(find_events(event="test.one")) == 2
    assert len(find_events(account_id=account)) == 2
    assert len(find_events(application_id=application)) == 1


def test_the_admin_shows_events_but_does_not_allow_changes(admin_client):
    record_event("test.event")

    assert admin_client.get(reverse("admin:audit_auditevent_changelist")).status_code == 200
    assert admin_client.get(reverse("admin:audit_auditevent_add")).status_code == 403
