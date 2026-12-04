import uuid

from django.db import models

from apps.applications.domain.api_keys import generate_key, hash_key


class Application(models.Model):
    """An integrating application with its own isolated user population."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=50, unique=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ApiKey(models.Model):
    """Credentials an integrating application uses to call this service.

    Only a keyed hash is stored; the full key is shown once, when it is created.
    """

    class Kind(models.TextChoices):
        PUBLISHABLE = "publishable", "Publishable (safe in browsers and mobile apps)"
        SECRET = "secret", "Secret (servers only)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    application = models.ForeignKey(
        Application,
        on_delete=models.PROTECT,
        related_name="api_keys",
    )
    kind = models.CharField(max_length=12, choices=Kind.choices)
    name = models.CharField(max_length=100)
    prefix = models.CharField(max_length=32, unique=True, editable=False)
    key_hash = models.CharField(max_length=64, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    def assign_new_secret(self, hmac_key: str) -> str:
        """Generate a new key for this record and return it (it cannot be recovered later)."""
        raw, prefix = generate_key(self.kind)
        self.prefix = prefix
        self.key_hash = hash_key(hmac_key=hmac_key, raw=raw)
        return raw

    def __str__(self):
        return f"{self.name} ({self.kind}, {self.prefix})"
