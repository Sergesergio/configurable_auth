import uuid

from django.core.exceptions import ValidationError
from django.db import models

from apps.authorization.domain.exceptions import InvalidRoleDefinition
from apps.authorization.domain.validation import normalize_permissions, validate_role_name


class Role(models.Model):
    """A named set of permissions, defined per application."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        related_name="roles",
    )
    name = models.CharField(max_length=50)
    description = models.CharField(max_length=200, blank=True)
    permissions = models.JSONField(
        default=list,
        blank=True,
        help_text='A JSON list of permission codes, for example ["posts.read", "posts.write"].',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["application", "name"], name="roles_unique_name_per_application"
            ),
        ]

    def clean(self):
        try:
            self.name = validate_role_name(self.name)
            self.permissions = normalize_permissions(self.permissions)
        except InvalidRoleDefinition as exc:
            raise ValidationError(str(exc)) from exc

    def __str__(self):
        return self.name


class RoleAssignment(models.Model):
    """Gives an account a role. The account and the role must belong to the same application."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    account = models.ForeignKey(
        "accounts.Account",
        on_delete=models.CASCADE,
        related_name="role_assignments",
    )
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="assignments")
    assigned_by = models.CharField(max_length=80, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["account", "role"], name="role_assignment_unique"),
        ]

    def clean(self):
        if (
            self.account_id
            and self.role_id
            and self.account.application_id != self.role.application_id
        ):
            raise ValidationError("The account and the role belong to different applications.")

    def __str__(self):
        return f"{self.account_id} -> {self.role_id}"
