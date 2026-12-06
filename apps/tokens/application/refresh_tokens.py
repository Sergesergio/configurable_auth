from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.audit.public import AuditEvents, record_event
from apps.sessions.public import (
    SessionNotActive,
    SessionRevokeReason,
    create_session,
    get_active_session,
    revoke_session,
)
from apps.tokens.application.access_tokens import issue_access_token
from apps.tokens.domain.exceptions import InvalidRefreshToken
from apps.tokens.domain.models import RefreshToken
from apps.tokens.domain.refresh import generate_refresh_token, hash_refresh_token
from apps.tokens.domain.results import TokenPair


def issue_token_pair(*, session_id) -> TokenPair:
    """Issue an access token and a fresh refresh token for an active session."""
    access = issue_access_token(session_id=session_id)
    raw = generate_refresh_token()
    expires_at = timezone.now() + timedelta(seconds=settings.REFRESH_TOKEN_TTL_SECONDS)
    RefreshToken.objects.create(
        session_id=session_id, token_hash=hash_refresh_token(raw), expires_at=expires_at
    )
    return TokenPair(
        access_token=access.token,
        access_expires_at=access.expires_at,
        refresh_token=raw,
        refresh_expires_at=expires_at,
        session_id=str(session_id),
    )


def start_session_tokens(*, account_id, user_agent: str = "") -> TokenPair:
    """Open a new session for an account and issue its first token pair."""
    with transaction.atomic():
        session = create_session(account_id=account_id, user_agent=user_agent)
        return issue_token_pair(session_id=session.id)


def _usable_session(token, application_id):
    """The token's session if it is active and belongs to the calling application, else None."""
    try:
        session = get_active_session(token.session_id)
    except SessionNotActive:
        return None
    if application_id is not None and str(session.application_id) != str(application_id):
        return None
    return session


def refresh_tokens(raw_token: str, *, application_id=None) -> TokenPair:
    """Exchange a refresh token for a new pair. Each refresh token works exactly once.

    Presenting a token that was already used means it may have been stolen, so the whole
    session is revoked. Every failure raises the same InvalidRefreshToken.
    """
    token_hash = hash_refresh_token((raw_token or "").strip())
    reused = None
    pair = None
    with transaction.atomic():
        token = RefreshToken.objects.select_for_update().filter(token_hash=token_hash).first()
        session = _usable_session(token, application_id) if token else None
        if session is None:
            raise InvalidRefreshToken()
        if token.used_at is not None:
            reused = session
        elif token.expires_at <= timezone.now():
            raise InvalidRefreshToken()
        else:
            token.used_at = timezone.now()
            token.save(update_fields=["used_at"])
            pair = issue_token_pair(session_id=session.id)
    # Revoke after the transaction commits, so the revocation is never rolled back.
    if reused is not None:
        revoke_session(reused.id, reason=SessionRevokeReason.REUSE_DETECTED, actor="system")
        record_event(
            AuditEvents.REFRESH_REUSE_DETECTED,
            outcome="failure",
            actor=f"account:{reused.account_id}",
            application_id=reused.application_id,
            account_id=reused.account_id,
            session_id=reused.id,
        )
        raise InvalidRefreshToken()
    return pair


def revoke_by_refresh_token(raw_token: str, *, application_id=None) -> None:
    """Sign out: end the session a refresh token belongs to. Unknown tokens do nothing."""
    token = RefreshToken.objects.filter(
        token_hash=hash_refresh_token((raw_token or "").strip())
    ).first()
    session = _usable_session(token, application_id) if token else None
    if session is not None:
        revoke_session(
            session.id,
            reason=SessionRevokeReason.LOGOUT,
            actor=f"account:{session.account_id}",
        )
