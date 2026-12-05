"""Django discovers models here; they are defined in the domain layer."""

from apps.sessions.domain.models import Session

__all__ = ["Session"]
