import ipaddress
import logging

from django.db import transaction

from apps.audit.domain.fingerprint import target_fingerprint
from apps.audit.domain.models import AuditEvent

logger = logging.getLogger(__name__)

MAX_METADATA_ITEMS = 10
MAX_TEXT = 200


def _clean_metadata(metadata) -> dict:
    """Keep only small flat values, so nothing bulky or nested ends up in the trail."""
    clean = {}
    for key, value in list((metadata or {}).items())[:MAX_METADATA_ITEMS]:
        if isinstance(value, bool | int | float):
            clean[str(key)[:50]] = value
        elif isinstance(value, str):
            clean[str(key)[:50]] = value[:MAX_TEXT]
    return clean


def _valid_ip(value):
    try:
        return str(ipaddress.ip_address(str(value).strip()))
    except ValueError:
        return None


def record_event(
    event: str,
    *,
    outcome: str = "success",
    actor: str = "",
    application_id=None,
    account_id=None,
    session_id=None,
    target_kind: str = "",
    target_value: str = "",
    ip_address=None,
    metadata=None,
) -> None:
    """Append an event to the audit trail.

    Best effort: it never raises, and it writes inside its own savepoint, so a problem here
    can neither break the request being audited nor poison its database transaction.
    """
    try:
        row = AuditEvent(
            event=event[:60],
            outcome=outcome[:10],
            actor=actor[:80],
            application_id=application_id,
            account_id=account_id,
            session_id=session_id,
            target_kind=target_kind[:10],
            target_fingerprint=(
                target_fingerprint(application_id, target_kind, target_value)
                if target_value
                else ""
            ),
            ip_address=_valid_ip(ip_address) if ip_address else None,
            metadata=_clean_metadata(metadata),
        )
        with transaction.atomic():
            row.save()
    except Exception:
        logger.exception("Could not record audit event %r", event)


def find_events(*, event=None, account_id=None, application_id=None, limit: int = 100) -> list:
    """Newest first. A read-only helper for operators and tests."""
    queryset = AuditEvent.objects.all()
    if event:
        queryset = queryset.filter(event=event)
    if account_id:
        queryset = queryset.filter(account_id=account_id)
    if application_id:
        queryset = queryset.filter(application_id=application_id)
    return list(queryset[:limit])


def scrub_account_events(account_id) -> int:
    """Remove the personal data (IP address, target fingerprint) from an account's events.

    The events themselves stay, so the history of what happened is kept without identifying anyone.
    """
    return AuditEvent.objects.filter(account_id=account_id).update(
        ip_address=None, target_fingerprint=""
    )
