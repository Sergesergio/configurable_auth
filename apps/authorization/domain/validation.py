import re

from apps.authorization.domain.exceptions import InvalidRoleDefinition

ROLE_NAME = re.compile(r"^[a-z][a-z0-9_-]{0,49}$")
PERMISSION_CODE = re.compile(r"^[a-z0-9][a-z0-9_.:-]{0,63}$")
MAX_PERMISSIONS_PER_ROLE = 100
MAX_ROLES_PER_ACCOUNT = 20  # keeps access tokens a sensible size


def validate_role_name(name) -> str:
    if not isinstance(name, str) or not ROLE_NAME.fullmatch(name):
        raise InvalidRoleDefinition(
            "Role names start with a lowercase letter and use only lowercase letters, "
            "digits, '_' and '-' (at most 50 characters)."
        )
    return name


def normalize_permissions(codes) -> list[str]:
    """Lowercase, de-duplicate and sort permission codes, rejecting anything malformed."""
    if not isinstance(codes, list | tuple | set):
        raise InvalidRoleDefinition("Permissions must be a list of codes.")
    cleaned = {str(code).strip().lower() for code in codes}
    for code in cleaned:
        if not PERMISSION_CODE.fullmatch(code):
            raise InvalidRoleDefinition(
                "Permission codes use only lowercase letters, digits, '_', '.', ':' and '-' "
                "(at most 64 characters)."
            )
    if len(cleaned) > MAX_PERMISSIONS_PER_ROLE:
        raise InvalidRoleDefinition(
            f"A role can hold at most {MAX_PERMISSIONS_PER_ROLE} permissions."
        )
    return sorted(cleaned)
