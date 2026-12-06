"""Public interface of the identities module.

Other modules may import only from this file.
"""

from apps.identities.application.queries import list_identities
from apps.identities.application.services import (
    add_identity,
    identity_exists,
    normalize_identity_value,
)
from apps.identities.application.verification import add_verified_identity, find_account_id
from apps.identities.domain.exceptions import IdentityAlreadyExists, InvalidIdentityValue
from apps.identities.domain.models import Identity

IdentityKind = Identity.Kind

__all__ = [
    "IdentityAlreadyExists",
    "IdentityKind",
    "InvalidIdentityValue",
    "add_identity",
    "add_verified_identity",
    "find_account_id",
    "identity_exists",
    "list_identities",
    "normalize_identity_value",
]
