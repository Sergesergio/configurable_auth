"""Public interface of the identities module.

Other modules may import only from this file.
"""

from apps.identities.application.services import (
    add_identity,
    identity_exists,
    normalize_identity_value,
)
from apps.identities.domain.exceptions import IdentityAlreadyExists, InvalidIdentityValue
from apps.identities.domain.models import Identity

IdentityKind = Identity.Kind

__all__ = [
    "IdentityAlreadyExists",
    "IdentityKind",
    "InvalidIdentityValue",
    "add_identity",
    "identity_exists",
    "normalize_identity_value",
]
