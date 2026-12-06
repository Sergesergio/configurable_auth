from django.contrib import admin

from apps.audit.public import AuditEvents, record_event
from apps.authorization.domain.models import Role, RoleAssignment


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "application", "permission_count", "updated_at")
    list_filter = ("application",)
    search_fields = ("name",)
    readonly_fields = ("id", "created_at", "updated_at")

    @admin.display(description="Permissions")
    def permission_count(self, obj):
        return len(obj.permissions)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        record_event(
            AuditEvents.ROLE_DEFINED,
            actor=f"operator:{request.user.pk}",
            application_id=obj.application_id,
            metadata={"role": obj.name, "permissions": len(obj.permissions), "created": not change},
        )

    def delete_model(self, request, obj):
        application_id, name = obj.application_id, obj.name
        super().delete_model(request, obj)
        record_event(
            AuditEvents.ROLE_DELETED,
            actor=f"operator:{request.user.pk}",
            application_id=application_id,
            metadata={"role": name},
        )


@admin.register(RoleAssignment)
class RoleAssignmentAdmin(admin.ModelAdmin):
    list_display = ("account", "role", "assigned_by", "created_at")
    list_filter = ("role__application", "role")
    raw_id_fields = ("account",)
    readonly_fields = ("id", "assigned_by", "created_at")

    def save_model(self, request, obj, form, change):
        actor = f"operator:{request.user.pk}"
        if not change:
            obj.assigned_by = actor
        super().save_model(request, obj, form, change)
        if not change:
            record_event(
                AuditEvents.ROLE_ASSIGNED,
                actor=actor,
                application_id=obj.role.application_id,
                account_id=obj.account_id,
                metadata={"role": obj.role.name},
            )

    def delete_model(self, request, obj):
        details = (obj.role.application_id, obj.account_id, obj.role.name)
        super().delete_model(request, obj)
        record_event(
            AuditEvents.ROLE_REVOKED,
            actor=f"operator:{request.user.pk}",
            application_id=details[0],
            account_id=details[1],
            metadata={"role": details[2]},
        )
