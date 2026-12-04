"""Django discovers models here; they are defined in the domain layer."""

from apps.operators.domain.models import Operator

__all__ = ["Operator"]
