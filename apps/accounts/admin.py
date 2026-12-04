from django.contrib import admin

from apps.accounts.domain.models import Account


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ("id", "application", "status", "created_at")
    list_filter = ("application", "status")
    readonly_fields = ("id", "created_at", "updated_at")
