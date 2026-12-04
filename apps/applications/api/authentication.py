from dataclasses import dataclass

from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework import authentication, exceptions

from apps.applications.application.api_keys import authenticate_api_key
from apps.applications.domain.exceptions import InvalidApiKey
from apps.applications.domain.models import ApiKey, Application

API_KEY_HEADER = "X-API-Key"


@dataclass(frozen=True)
class ApiClient:
    """The authenticated integrating application, exposed as request.user."""

    application: Application
    api_key: ApiKey
    is_authenticated: bool = True

    @property
    def application_id(self):
        return self.application.id

    @property
    def is_secret(self) -> bool:
        return self.api_key.kind == ApiKey.Kind.SECRET


class ApiKeyAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        raw = request.headers.get(API_KEY_HEADER)
        if not raw:
            return None
        try:
            authenticated = authenticate_api_key(raw)
        except InvalidApiKey as exc:
            raise exceptions.AuthenticationFailed("Invalid API key.") from exc
        return ApiClient(authenticated.application, authenticated.api_key), authenticated.api_key

    def authenticate_header(self, request):
        return "ApiKey"


class ApiKeyAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = "apps.applications.api.authentication.ApiKeyAuthentication"
    name = "ApiKeyAuth"

    def get_security_definition(self, auto_schema):
        return {"type": "apiKey", "in": "header", "name": API_KEY_HEADER}
