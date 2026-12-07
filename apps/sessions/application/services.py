from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.accounts.public import get_account
from apps.audit.public import AuditEvents, record_event
from apps.sessions.domain.exceptions import SessionNotActive
from apps.sessions.domain.models import Session

ACTIVE_ACCOUNT = "active"


def create_session(*, account_id, user_agent: str = "") -> Session:
    account = get_account(account_id)
    return Session.objects.create(
        application_id=account.application_id,
        account_id=account.id,
        user_agent=user_agent[:200],
    )


def get_active_session(session_id) -> Session:
    """The session, if it is not revoked and its account is not disabled."""
    try:
        session = Session.objects.select_related("account").get(
            pk=session_id, revoked_at__isnull=True
        )
    except (Session.DoesNotExist, ValidationError) as exc:
        raise SessionNotActive(str(session_id)) from exc
    if session.account.status != ACTIVE_ACCOUNT:
        raise SessionNotActive(str(session_id))
    return session


def revoke_session(session_id, reason=Session.RevokeReason.LOGOUT, actor: str = "") -> None:
    """End a session and record it. The first revocation wins; later calls change nothing."""
    updated = Session.objects.filter(pk=session_id, revoked_at__isnull=True).update(
        revoked_at=timezone.now(), revoked_reason=reason
    )
    if not updated:
        return
    session = Session.objects.get(pk=session_id)
    record_event(
        AuditEvents.SESSION_REVOKED,
        actor=actor or "system",
        application_id=session.application_id,
        account_id=session.account_id,
        session_id=session.id,
        metadata={"reason": str(reason)},
    )


def list_active_sessions(account_id) -> list[Session]:
    return list(
        Session.objects.filter(account_id=account_id, revoked_at__isnull=True).order_by(
            "-created_at"
        )
    )
