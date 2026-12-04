"""Django discovers models here; they are defined in the domain layer."""

from apps.authentication.domain.models import OtpChallenge

__all__ = ["OtpChallenge"]
