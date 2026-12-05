from apps.authentication.application.rate_limiting import enforce_refresh_limit
from apps.tokens.public import TokenPair, refresh_tokens, revoke_by_refresh_token


def refresh_session(*, refresh_token: str, application_id, client_ip: str) -> TokenPair:
    """Rate limit, then exchange a refresh token for a new token pair."""
    enforce_refresh_limit(client_ip=client_ip)
    return refresh_tokens(refresh_token, application_id=application_id)


def sign_out(*, refresh_token: str, application_id, client_ip: str) -> None:
    """Rate limit, then end the session the refresh token belongs to."""
    enforce_refresh_limit(client_ip=client_ip)
    revoke_by_refresh_token(refresh_token, application_id=application_id)
