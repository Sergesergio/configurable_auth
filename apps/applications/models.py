"""Django discovers models here; they are defined in the domain layer."""

from apps.applications.domain.models import ApiKey, Application

__all__ = ["ApiKey", "Application"]
