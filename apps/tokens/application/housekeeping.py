from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from apps.tokens.domain.models import RefreshToken


def purge_expired_refresh_tokens(*, batch_size: int = 1000) -> int:
    """Delete refresh tokens that expired more than REFRESH_PURGE_AFTER_DAYS ago."""
    cutoff = timezone.now() - timedelta(days=settings.REFRESH_PURGE_AFTER_DAYS)
    total = 0
    while True:
        ids = list(
            RefreshToken.objects.filter(expires_at__lt=cutoff).values_list("pk", flat=True)[
                :batch_size
            ]
        )
        if not ids:
            return total
        total += RefreshToken.objects.filter(pk__in=ids).delete()[0]
