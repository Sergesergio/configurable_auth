import uuid

from django.db import models


class Session(models.Model):
    """A signed-in period for one account. Revoking it ends every token issued for it."""

    class RevokeReason(models.TextChoices):
        LOGOUT = "logout", "Signed out"
        REUSE_DETECTED = "reuse_detected", "Refresh token reuse detected"
        ADMIN = "admin", "Revoked by an operator"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        related_name="auth_sessions",
    )
    account = models.ForeignKey(
        "accounts.Account",
        on_delete=models.CASCADE,
        related_name="auth_sessions",
    )
    user_agent = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_reason = models.CharField(max_length=20, blank=True, choices=RevokeReason.choices)

    class Meta:
        indexes = [models.Index(fields=["account", "created_at"], name="session_account_idx")]

    def __str__(self):
        return str(self.id)
