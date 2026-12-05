"""Public interface of the sessions module.

Other modules may import only from this file.
"""

from apps.sessions.application.services import (
    create_session,
    get_active_session,
    list_active_sessions,
    revoke_session,
)
from apps.sessions.domain.exceptions import SessionNotActive
from apps.sessions.domain.models import Session

SessionRevokeReason = Session.RevokeReason

__all__ = [
    "SessionNotActive",
    "SessionRevokeReason",
    "create_session",
    "get_active_session",
    "list_active_sessions",
    "revoke_session",
]
