"""Public interface of the authorization module.

Other modules may import only from this file.
"""

from apps.authorization.application.roles import (
    delete_role,
    get_account_authorization,
    get_authorization,
    has_permission,
    list_roles,
    set_account_roles,
    upsert_role,
)
from apps.authorization.domain.exceptions import InvalidRoleDefinition, UnknownRoles
from apps.authorization.domain.results import AccountAuthorization

__all__ = [
    "AccountAuthorization",
    "InvalidRoleDefinition",
    "UnknownRoles",
    "delete_role",
    "get_account_authorization",
    "get_authorization",
    "has_permission",
    "list_roles",
    "set_account_roles",
    "upsert_role",
]
