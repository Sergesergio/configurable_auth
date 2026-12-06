"""Django discovers models here; they are defined in the domain layer."""

from apps.audit.domain.models import AuditEvent

__all__ = ["AuditEvent"]
