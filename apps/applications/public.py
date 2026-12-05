"""Public interface of the applications module.

Other modules may import only from this file.
"""

from apps.applications.api.client_ip import get_client_ip
from apps.applications.application.api_keys import (
    AuthenticatedKey,
    CreatedApiKey,
    authenticate_api_key,
    create_api_key,
    revoke_api_key,
)
from apps.applications.application.services import get_active_application, register_application
from apps.applications.domain.exceptions import ApplicationNotFound, InvalidApiKey
from apps.applications.domain.models import ApiKey

ApiKeyKind = ApiKey.Kind

__all__ = [
    "ApiKeyKind",
    "ApplicationNotFound",
    "AuthenticatedKey",
    "CreatedApiKey",
    "InvalidApiKey",
    "authenticate_api_key",
    "create_api_key",
    "get_active_application",
    "get_client_ip",
    "register_application",
    "revoke_api_key",
]
