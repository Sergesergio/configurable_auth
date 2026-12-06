"""Django discovers models here; they are defined in the domain layer."""

from apps.authorization.domain.models import Role, RoleAssignment

__all__ = ["Role", "RoleAssignment"]
