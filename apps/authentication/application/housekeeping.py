from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from apps.authentication.domain.models import OtpChallenge


def purge_expired_challenges(*, batch_size: int = 1000) -> int:
    """Delete codes that expired more than OTP_PURGE_AFTER_DAYS ago, whether used or not."""
    cutoff = timezone.now() - timedelta(days=settings.OTP_PURGE_AFTER_DAYS)
    total = 0
    while True:
        ids = list(
            OtpChallenge.objects.filter(expires_at__lt=cutoff).values_list("pk", flat=True)[
                :batch_size
            ]
        )
        if not ids:
            return total
        total += OtpChallenge.objects.filter(pk__in=ids).delete()[0]
