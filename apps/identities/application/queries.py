from apps.identities.domain.models import Identity


def list_identities(account_id) -> list[Identity]:
    """Every identity attached to an account, oldest first."""
    return list(Identity.objects.filter(account_id=account_id).order_by("created_at"))
