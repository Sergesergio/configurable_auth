"""Django discovers models here; they are defined in the domain layer."""

from apps.applications.domain.models import Application

__all__ = ["Application"]
