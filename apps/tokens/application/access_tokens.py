import uuid
from datetime import UTC, datetime, timedelta

from django.conf import settings
from django.utils import timezone

from apps.authorization.public import get_account_authorization
from apps.sessions.public import SessionNotActive, get_active_session
from apps.tokens.domain.claims import AccessClaims
from apps.tokens.domain.exceptions import InvalidAccessToken
from apps.tokens.domain.results import IssuedAccessToken
from apps.tokens.infrastructure import jwt_codec


def issue_access_token(*, session_id) -> IssuedAccessToken:
    """Sign a short-lived access token for an active session.

    The token carries the account's roles and permissions as they are right now; a change
    reaches new tokens immediately and existing ones when they expire (10 minutes).
    """
    session = get_active_session(session_id)
    authorization = get_account_authorization(session.account_id)
    now = timezone.now()
    expires_at = now + timedelta(seconds=settings.JWT_ACCESS_TTL_SECONDS)
    payload = {
        "iss": settings.JWT_ISSUER,
        "sub": str(session.account_id),
        "aud": str(session.application_id),
        "sid": str(session.id),
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "roles": list(authorization.roles),
        "permissions": list(authorization.permissions),
    }
    return IssuedAccessToken(token=jwt_codec.encode(payload), expires_at=expires_at)


def verify_access_token(token: str, *, application_id=None) -> AccessClaims:
    """Offline check (signature, expiry, issuer, optionally audience), like an integrator does."""
    audience = str(application_id) if application_id else None
    payload = jwt_codec.decode(token, audience=audience)
    return AccessClaims(
        account_id=payload["sub"],
        application_id=payload["aud"],
        session_id=payload["sid"],
        token_id=payload["jti"],
        issued_at=datetime.fromtimestamp(payload["iat"], tz=UTC),
        expires_at=datetime.fromtimestamp(payload["exp"], tz=UTC),
        roles=tuple(payload.get("roles", ())),
        permissions=tuple(payload.get("permissions", ())),
    )


def authenticate_access_token(token: str) -> AccessClaims:
    """Verify the token and that its session is still active (revocation takes effect at once)."""
    claims = verify_access_token(token)
    try:
        get_active_session(claims.session_id)
    except SessionNotActive as exc:
        raise InvalidAccessToken("The session has been revoked.") from exc
    return claims


def get_jwks() -> dict:
    return jwt_codec.public_jwks()
