from django.conf import settings
from django.contrib import admin, messages

from apps.applications.domain.models import ApiKey, Application
from apps.audit.public import AuditEvents, record_event


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(ApiKey)
class ApiKeyAdmin(admin.ModelAdmin):
    """Create keys here; the full key is displayed once, right after saving."""

    list_display = (
        "name",
        "application",
        "kind",
        "prefix",
        "created_at",
        "expires_at",
        "revoked_at",
    )
    list_filter = ("application", "kind")
    search_fields = ("name", "prefix")

    def get_fields(self, request, obj=None):
        if obj is None:
            return ("application", "kind", "name", "expires_at")
        return ("application", "kind", "name", "prefix", "created_at", "expires_at", "revoked_at")

    def get_readonly_fields(self, request, obj=None):
        if obj is None:
            return ()
        return ("application", "kind", "prefix", "created_at")

    def save_model(self, request, obj, form, change):
        actor = f"operator:{request.user.pk}"
        if change:
            super().save_model(request, obj, form, change)
            if "revoked_at" in form.changed_data and obj.revoked_at is not None:
                record_event(
                    AuditEvents.API_KEY_REVOKED,
                    actor=actor,
                    application_id=obj.application_id,
                    metadata={"key_prefix": obj.prefix},
                )
            return
        raw = obj.assign_new_secret(settings.API_KEY_HMAC_KEY)
        super().save_model(request, obj, form, change)
        record_event(
            AuditEvents.API_KEY_CREATED,
            actor=actor,
            application_id=obj.application_id,
            metadata={"key_prefix": obj.prefix, "kind": obj.kind},
        )
        messages.success(
            request,
            f"API key for {obj.name}. Copy it now, it is shown only once: {raw}",
        )
