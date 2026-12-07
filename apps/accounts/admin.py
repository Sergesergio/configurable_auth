from django.contrib import admin

from apps.accounts.application.services import delete_account, set_account_status
from apps.accounts.domain.models import Account
from apps.audit.public import AuditEvents, record_event


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ("id", "application", "status", "created_at")
    list_filter = ("application", "status")
    readonly_fields = ("id", "created_at", "updated_at")
    actions = ["disable_selected", "enable_selected"]

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        return (*fields, "application") if obj else fields

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change and "status" in form.changed_data:
            event = (
                AuditEvents.ACCOUNT_ENABLED
                if obj.status == Account.Status.ACTIVE
                else AuditEvents.ACCOUNT_DISABLED
            )
            record_event(
                event,
                actor=f"operator:{request.user.pk}",
                application_id=obj.application_id,
                account_id=obj.id,
            )

    @admin.action(description="Disable selected accounts (their sessions stop working at once)")
    def disable_selected(self, request, queryset):
        for account in queryset:
            set_account_status(
                application_id=account.application_id,
                account_id=account.id,
                active=False,
                actor=f"operator:{request.user.pk}",
            )

    @admin.action(description="Enable selected accounts")
    def enable_selected(self, request, queryset):
        for account in queryset:
            set_account_status(
                application_id=account.application_id,
                account_id=account.id,
                active=True,
                actor=f"operator:{request.user.pk}",
            )

    def delete_model(self, request, obj):
        delete_account(
            application_id=obj.application_id,
            account_id=obj.id,
            actor=f"operator:{request.user.pk}",
        )

    def delete_queryset(self, request, queryset):
        for account in queryset:
            self.delete_model(request, account)
