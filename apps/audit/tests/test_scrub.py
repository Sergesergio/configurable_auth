import uuid

import pytest

from apps.audit.public import find_events, record_event, scrub_account_events

pytestmark = pytest.mark.django_db


def test_scrubbing_removes_personal_data_but_keeps_the_events():
    account = uuid.uuid4()
    record_event(
        "test.event",
        account_id=account,
        ip_address="203.0.113.7",
        target_kind="email",
        target_value="a@example.com",
    )
    record_event("test.other", account_id=uuid.uuid4(), ip_address="203.0.113.8")

    assert scrub_account_events(account) == 1

    [event] = find_events(account_id=account)
    assert event.ip_address is None and event.target_fingerprint == ""
    assert event.target_kind == "email"
    assert str(find_events(event="test.other")[0].ip_address) == "203.0.113.8"
