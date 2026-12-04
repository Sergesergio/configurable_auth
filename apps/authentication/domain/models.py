import uuid

from django.db import models


class OtpChallenge(models.Model):
    """One issued one-time code. Only a keyed hash of the code is stored."""

    class Purpose(models.TextChoices):
        REGISTRATION = "registration", "Registration"
        LOGIN = "login", "Login"
        LINK_IDENTITY = "link_identity", "Link identity"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        related_name="otp_challenges",
    )
    kind = models.CharField(max_length=10)
    value = models.CharField(max_length=320)
    purpose = models.CharField(max_length=20, choices=Purpose.choices)
    code_hash = models.CharField(max_length=64)
    attempts = models.PositiveSmallIntegerField(default=0)
    expires_at = models.DateTimeField()
    closed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(
                fields=["application", "kind", "value", "purpose", "created_at"],
                name="otp_target_lookup_idx",
            ),
        ]
