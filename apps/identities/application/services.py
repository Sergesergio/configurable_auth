from django.db import IntegrityError, transaction

from apps.accounts.public import get_account
from apps.identities.domain.exceptions import IdentityAlreadyExists
from apps.identities.domain.models import Identity
from apps.identities.domain.normalization import normalize


def add_identity(*, account_id, kind: str, value: str) -> Identity:
    """Attach an email or phone identity to an account.

    The identity inherits the account's application, so uniqueness is enforced per
    application by the database constraint.
    """
    account = get_account(account_id)
    kind, normalized = normalize(kind, value)
    try:
        with transaction.atomic():
            return Identity.objects.create(
                application_id=account.application_id,
                account_id=account.id,
                kind=kind,
                value=normalized,
            )
    except IntegrityError as exc:
        taken = Identity.objects.filter(
            application_id=account.application_id, kind=kind, value=normalized
        ).exists()
        if taken:
            raise IdentityAlreadyExists(
                f"{kind} identity already exists in this application."
            ) from exc
        raise


def normalize_identity_value(kind: str, value: str) -> tuple[str, str]:
    """Return (kind, normalized value); raises InvalidIdentityValue."""
    return normalize(kind, value)


def identity_exists(*, application_id, kind: str, value: str) -> bool:
    """True if this email or phone is already registered in the application."""
    kind, normalized = normalize(kind, value)
    return Identity.objects.filter(
        application_id=application_id, kind=kind, value=normalized
    ).exists()
