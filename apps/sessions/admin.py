from django.contrib import admin

from apps.sessions.application.services import revoke_session
from apps.sessions.domain.models import Session


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    """View-only list of sessions, with an action to revoke them."""

    list_display = ("id", "account", "application", "created_at", "revoked_at", "revoked_reason")
    list_filter = ("application", "revoked_reason")
    list_select_related = ("account", "application")
    actions = ["revoke_selected"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.action(description="Revoke selected sessions")
    def revoke_selected(self, request, queryset):
        for session in queryset:
            revoke_session(
                session.id,
                reason=Session.RevokeReason.ADMIN,
                actor=f"operator:{request.user.pk}",
            )
