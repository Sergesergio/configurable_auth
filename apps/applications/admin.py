from django.conf import settings
from django.contrib import admin, messages

from apps.applications.domain.models import ApiKey, Application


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
        if change:
            super().save_model(request, obj, form, change)
            return
        raw = obj.assign_new_secret(settings.API_KEY_HMAC_KEY)
        super().save_model(request, obj, form, change)
        messages.success(
            request,
            f"API key for {obj.name}. Copy it now, it is shown only once: {raw}",
        )
