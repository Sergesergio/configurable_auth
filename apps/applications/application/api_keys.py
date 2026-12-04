from dataclasses import dataclass

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.applications.application.services import get_active_application
from apps.applications.domain.api_keys import hash_key, hashes_match, parse_key
from apps.applications.domain.exceptions import InvalidApiKey
from apps.applications.domain.models import ApiKey, Application


@dataclass(frozen=True)
class CreatedApiKey:
    api_key: ApiKey
    key: str  # the only time the full key is available


@dataclass(frozen=True)
class AuthenticatedKey:
    application: Application
    api_key: ApiKey


def create_api_key(*, application_id, kind: str, name: str, expires_at=None) -> CreatedApiKey:
    application = get_active_application(application_id)
    kind = ApiKey.Kind(kind).value
    for _ in range(3):
        api_key = ApiKey(application=application, kind=kind, name=name, expires_at=expires_at)
        raw = api_key.assign_new_secret(settings.API_KEY_HMAC_KEY)
        try:
            with transaction.atomic():
                api_key.save()
        except IntegrityError:
            continue
        return CreatedApiKey(api_key=api_key, key=raw)
    raise RuntimeError("Could not generate a unique API key prefix.")


def authenticate_api_key(raw: str) -> AuthenticatedKey:
    """Return the application and key for a valid key, or raise InvalidApiKey."""
    raw = (raw or "").strip()
    try:
        kind, prefix = parse_key(raw)
    except ValueError as exc:
        raise InvalidApiKey() from exc
    api_key = ApiKey.objects.select_related("application").filter(prefix=prefix).first()
    if api_key is None:
        raise InvalidApiKey()
    expected = hash_key(hmac_key=settings.API_KEY_HMAC_KEY, raw=raw)
    now = timezone.now()
    if (
        not hashes_match(api_key.key_hash, expected)
        or api_key.kind != kind
        or api_key.revoked_at is not None
        or (api_key.expires_at is not None and api_key.expires_at <= now)
        or not api_key.application.is_active
    ):
        raise InvalidApiKey()
    return AuthenticatedKey(application=api_key.application, api_key=api_key)


def revoke_api_key(api_key_id) -> None:
    ApiKey.objects.filter(pk=api_key_id, revoked_at__isnull=True).update(revoked_at=timezone.now())
