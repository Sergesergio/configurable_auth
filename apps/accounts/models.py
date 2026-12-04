"""Django discovers models here; they are defined in the domain layer."""

from apps.accounts.domain.models import Account

__all__ = ["Account"]
