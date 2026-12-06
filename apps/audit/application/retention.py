from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from apps.audit.domain.models import AuditEvent


def purge_old_events(*, batch_size: int = 1000) -> int:
    """Delete events older than AUDIT_RETENTION_DAYS, in batches. Returns how many were removed."""
    cutoff = timezone.now() - timedelta(days=settings.AUDIT_RETENTION_DAYS)
    total = 0
    while True:
        ids = list(
            AuditEvent.objects.filter(created_at__lt=cutoff).values_list("pk", flat=True)[
                :batch_size
            ]
        )
        if not ids:
            return total
        total += AuditEvent.objects.filter(pk__in=ids).delete()[0]
