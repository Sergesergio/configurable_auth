"""Django discovers models here; they are defined in the domain layer."""

from apps.tokens.domain.models import RefreshToken

__all__ = ["RefreshToken"]
