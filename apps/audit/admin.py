from django.contrib import admin

from apps.audit.domain.models import AuditEvent


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    """A read-only view of the audit trail. Rows are never edited or deleted here."""

    list_display = (
        "created_at",
        "event",
        "outcome",
        "actor",
        "application_id",
        "account_id",
        "ip_address",
    )
    list_filter = ("event", "outcome")
    search_fields = ("account_id", "session_id", "application_id", "target_fingerprint", "actor")
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
