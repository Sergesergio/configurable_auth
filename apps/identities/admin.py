from django.contrib import admin

from apps.identities.domain.models import Identity


@admin.register(Identity)
class IdentityAdmin(admin.ModelAdmin):
    """View-only: identities are created through the service so they stay normalized."""

    list_display = ("value", "kind", "application", "account", "verified_at")
    list_filter = ("application", "kind")
    search_fields = ("value",)
    raw_id_fields = ("account",)
    readonly_fields = ("id", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
