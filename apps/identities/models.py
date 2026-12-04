"""Django discovers models here; they are defined in the domain layer."""

from apps.identities.domain.models import Identity

__all__ = ["Identity"]
