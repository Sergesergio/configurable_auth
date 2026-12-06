from django.utils import timezone

from apps.identities.application.services import add_identity
from apps.identities.domain.models import Identity
from apps.identities.domain.normalization import normalize


def add_verified_identity(*, account_id, kind: str, value: str) -> Identity:
    """Attach an identity whose ownership was just proven (for example with a one-time code)."""
    identity = add_identity(account_id=account_id, kind=kind, value=value)
    identity.verified_at = timezone.now()
    identity.save(update_fields=["verified_at"])
    return identity


def find_account_id(*, application_id, kind: str, value: str):
    """The account that owns this identity in the application, or None."""
    kind, normalized = normalize(kind, value)
    return (
        Identity.objects.filter(application_id=application_id, kind=kind, value=normalized)
        .values_list("account_id", flat=True)
        .first()
    )
