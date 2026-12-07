from django.utils import timezone

from apps.accounts.public import delete_account, get_account_in_application, set_account_status
from apps.audit.public import AuditEvents, find_events, record_event
from apps.authentication.domain.models import OtpChallenge
from apps.authorization.public import get_account_authorization
from apps.identities.public import list_identities
from apps.sessions.public import list_active_sessions

EXPORT_EVENT_LIMIT = 1000


def _identity_rows(account_id) -> list[dict]:
    return [
        {
            "kind": identity.kind,
            "value": identity.value,
            "verified_at": identity.verified_at,
            "created_at": identity.created_at,
        }
        for identity in list_identities(account_id)
    ]


def get_account_summary(*, application_id, account_id) -> dict:
    account = get_account_in_application(application_id=application_id, account_id=account_id)
    authorization = get_account_authorization(account.id)
    return {
        "id": str(account.id),
        "status": account.status,
        "created_at": account.created_at,
        "identities": _identity_rows(account.id),
        "roles": list(authorization.roles),
        "permissions": list(authorization.permissions),
        "active_sessions": len(list_active_sessions(account.id)),
    }


def change_account_status(*, application_id, account_id, active: bool, actor: str) -> dict:
    account = set_account_status(
        application_id=application_id, account_id=account_id, active=active, actor=actor
    )
    return {"id": str(account.id), "status": account.status}


def export_account_data(*, application_id, account_id, actor: str) -> dict:
    """Everything we hold about an account, for a data-access request. The export is audited."""
    account = get_account_in_application(application_id=application_id, account_id=account_id)
    authorization = get_account_authorization(account.id)
    events = find_events(account_id=account.id, limit=EXPORT_EVENT_LIMIT)
    export = {
        "exported_at": timezone.now(),
        "account": {
            "id": str(account.id),
            "status": account.status,
            "created_at": account.created_at,
        },
        "identities": _identity_rows(account.id),
        "roles": list(authorization.roles),
        "active_sessions": [
            {
                "id": str(session.id),
                "created_at": session.created_at,
                "user_agent": session.user_agent,
            }
            for session in list_active_sessions(account.id)
        ],
        "audit_events": [
            {
                "event": event.event,
                "outcome": event.outcome,
                "actor": event.actor,
                "created_at": event.created_at,
                "ip_address": str(event.ip_address) if event.ip_address else None,
                "metadata": event.metadata,
            }
            for event in events
        ],
    }
    record_event(
        AuditEvents.ACCOUNT_EXPORTED,
        actor=actor,
        application_id=account.application_id,
        account_id=account.id,
    )
    return export


def erase_account(*, application_id, account_id, actor: str) -> None:
    """Erase an account and every trace of its email addresses and phone numbers we can reach."""
    account = get_account_in_application(application_id=application_id, account_id=account_id)
    identities = list_identities(account.id)
    delete_account(application_id=application_id, account_id=account.id, actor=actor)
    for identity in identities:
        OtpChallenge.objects.filter(
            application_id=application_id, kind=identity.kind, value=identity.value
        ).delete()
