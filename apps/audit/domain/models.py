from django.db import models


class AuditEvent(models.Model):
    """One security-relevant event. Rows are append-only and hold no secrets or raw identities."""

    class Outcome(models.TextChoices):
        SUCCESS = "success", "Success"
        FAILURE = "failure", "Failure"

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    event = models.CharField(max_length=60)
    outcome = models.CharField(max_length=10, choices=Outcome.choices, default=Outcome.SUCCESS)
    # Who did it: "account:<id>", "operator:<id>", "system" or empty for an anonymous caller.
    actor = models.CharField(max_length=80, blank=True)
    # Plain ids, not foreign keys: the trail must survive deletion of what it describes.
    application_id = models.UUIDField(null=True, blank=True)
    account_id = models.UUIDField(null=True, blank=True)
    session_id = models.UUIDField(null=True, blank=True)
    target_kind = models.CharField(max_length=10, blank=True)
    # One-way fingerprint of the email or phone involved, so events can be correlated.
    target_fingerprint = models.CharField(max_length=64, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["event", "created_at"], name="audit_event_time_idx"),
            models.Index(fields=["application_id", "created_at"], name="audit_app_time_idx"),
            models.Index(fields=["account_id", "created_at"], name="audit_account_time_idx"),
        ]

    def __str__(self):
        return f"{self.event} ({self.outcome})"
