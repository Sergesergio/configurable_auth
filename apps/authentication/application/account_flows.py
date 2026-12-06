from dataclasses import dataclass
from datetime import datetime

from apps.authorization.public import get_account_authorization
from apps.identities.public import list_identities
from apps.sessions.public import SessionRevokeReason, list_active_sessions, revoke_session


@dataclass(frozen=True)
class Profile:
    account_id: str
    application_id: str
    session_id: str
    identities: list
    roles: tuple
    permissions: tuple


@dataclass(frozen=True)
class SessionInfo:
    id: str
    created_at: datetime
    user_agent: str
    current: bool


def get_profile(*, account_id, application_id, session_id) -> Profile:
    authorization = get_account_authorization(account_id)
    return Profile(
        account_id=str(account_id),
        application_id=str(application_id),
        session_id=str(session_id),
        identities=list_identities(account_id),
        roles=authorization.roles,
        permissions=authorization.permissions,
    )


def list_sessions(*, account_id, current_session_id) -> list[SessionInfo]:
    return [
        SessionInfo(
            id=str(session.id),
            created_at=session.created_at,
            user_agent=session.user_agent,
            current=str(session.id) == str(current_session_id),
        )
        for session in list_active_sessions(account_id)
    ]


def revoke_account_session(*, account_id, session_id) -> bool:
    """Sign out one of the account's own sessions. False if it is not one of its active sessions."""
    owned = {str(session.id) for session in list_active_sessions(account_id)}
    if str(session_id) not in owned:
        return False
    revoke_session(session_id, reason=SessionRevokeReason.LOGOUT, actor=f"account:{account_id}")
    return True
