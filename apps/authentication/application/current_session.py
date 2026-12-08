from apps.sessions.public import SessionRevokeReason, list_active_sessions, revoke_session


def get_current_session(*, account_id, application_id, session_id) -> dict | None:
    """The signed-in session of the caller, or None if it is no longer among the active ones."""
    for session in list_active_sessions(account_id):
        if str(session.id) == str(session_id):
            return {
                "id": str(session.id),
                "account_id": str(account_id),
                "application_id": str(application_id),
                "created_at": session.created_at,
                "user_agent": session.user_agent,
            }
    return None


def end_current_session(*, account_id, session_id) -> None:
    """Sign the caller out of this one session. Other sessions of the account are untouched."""
    revoke_session(session_id, reason=SessionRevokeReason.LOGOUT, actor=f"account:{account_id}")
