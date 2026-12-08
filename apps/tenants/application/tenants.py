from django.db import IntegrityError, transaction

from apps.applications.public import (
    ApiKeyKind,
    create_api_key,
    get_active_application,
    register_application,
)
from apps.audit.public import AuditEvents, record_event
from apps.tenants.domain.exceptions import TenantSlugTaken
from apps.tenants.domain.results import RegisteredTenant
from apps.tenants.domain.validation import validate_key_kind, validate_name, validate_slug


def register_tenant(*, name: str, slug: str, actor: str = "") -> RegisteredTenant:
    """Create a tenant (an application) with a first secret key and a first publishable key.

    The keys are returned once and can never be shown again.
    """
    name, slug = validate_name(name), validate_slug(slug)
    try:
        with transaction.atomic():
            application = register_application(name=name, slug=slug)
            secret = create_api_key(
                application_id=application.id, kind=ApiKeyKind.SECRET, name="default-server"
            )
            publishable = create_api_key(
                application_id=application.id, kind=ApiKeyKind.PUBLISHABLE, name="default-browser"
            )
    except IntegrityError as exc:
        raise TenantSlugTaken(slug) from exc
    record_event(
        AuditEvents.TENANT_REGISTERED,
        actor=actor,
        application_id=application.id,
        metadata={"slug": slug},
    )
    return RegisteredTenant(
        id=str(application.id),
        name=name,
        slug=slug,
        secret_key=secret.key,
        publishable_key=publishable.key,
    )


def get_tenant(tenant_id):
    """The tenant (application), or raises ApplicationNotFound."""
    return get_active_application(tenant_id)


def issue_tenant_key(*, tenant_id, kind: str, name: str = "", actor: str = "") -> str:
    """Create an extra API key for a tenant. The key is returned once."""
    application = get_active_application(tenant_id)
    kind = validate_key_kind(kind)
    created = create_api_key(
        application_id=application.id,
        kind=ApiKeyKind(kind),
        name=(name.strip() or f"extra-{kind}")[:100],
    )
    record_event(
        AuditEvents.TENANT_KEY_ISSUED,
        actor=actor,
        application_id=application.id,
        metadata={"kind": kind},
    )
    return created.key
