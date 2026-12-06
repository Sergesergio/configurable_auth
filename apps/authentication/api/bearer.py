from dataclasses import dataclass

from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework import authentication, exceptions

from apps.tokens.public import InvalidAccessToken, authenticate_access_token


@dataclass(frozen=True)
class AccountPrincipal:
    """The signed-in account, exposed as request.user on account endpoints."""

    account_id: str
    application_id: str
    session_id: str
    is_authenticated: bool = True


class AccessTokenAuthentication(authentication.BaseAuthentication):
    """Authorization: Bearer <access token>. A revoked session stops working immediately."""

    def authenticate(self, request):
        parts = authentication.get_authorization_header(request).split()
        if not parts or parts[0].lower() != b"bearer":
            return None
        if len(parts) != 2:
            raise exceptions.AuthenticationFailed("Invalid Authorization header.")
        try:
            claims = authenticate_access_token(parts[1].decode())
        except (InvalidAccessToken, UnicodeError) as exc:
            raise exceptions.AuthenticationFailed("Invalid or expired access token.") from exc
        principal = AccountPrincipal(
            account_id=claims.account_id,
            application_id=claims.application_id,
            session_id=claims.session_id,
        )
        return principal, claims

    def authenticate_header(self, request):
        return 'Bearer realm="api"'


class AccessTokenAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = "apps.authentication.api.bearer.AccessTokenAuthentication"
    name = "BearerAuth"

    def get_security_definition(self, auto_schema):
        return {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
