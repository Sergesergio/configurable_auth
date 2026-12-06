from django.db import transaction

from apps.accounts.public import AccountNotFound, get_account
from apps.audit.public import AuditEvents, record_event
from apps.authorization.domain.exceptions import InvalidRoleDefinition, UnknownRoles
from apps.authorization.domain.models import Role, RoleAssignment
from apps.authorization.domain.results import AccountAuthorization
from apps.authorization.domain.validation import (
    MAX_ROLES_PER_ACCOUNT,
    normalize_permissions,
    validate_role_name,
)


def _account_in_application(application_id, account_id):
    """The account, but only if it belongs to the application; otherwise it does not exist."""
    account = get_account(account_id)
    if str(account.application_id) != str(application_id):
        raise AccountNotFound(str(account_id))
    return account


def upsert_role(
    *, application_id, name: str, permissions, description: str = "", actor: str = ""
) -> Role:
    """Create a role, or replace the permissions of an existing one."""
    name = validate_role_name(name)
    permissions = normalize_permissions(permissions)
    role, created = Role.objects.update_or_create(
        application_id=application_id,
        name=name,
        defaults={"permissions": permissions, "description": description[:200]},
    )
    record_event(
        AuditEvents.ROLE_DEFINED,
        actor=actor,
        application_id=application_id,
        metadata={"role": name, "permissions": len(permissions), "created": created},
    )
    return role


def delete_role(*, application_id, name: str, actor: str = "") -> bool:
    """Delete a role and every assignment of it. False if there was no such role."""
    role = Role.objects.filter(application_id=application_id, name=name).first()
    if role is None:
        return False
    role.delete()
    record_event(
        AuditEvents.ROLE_DELETED,
        actor=actor,
        application_id=application_id,
        metadata={"role": name},
    )
    return True


def list_roles(*, application_id) -> list[Role]:
    return list(Role.objects.filter(application_id=application_id))


def get_account_authorization(account_id) -> AccountAuthorization:
    """The roles an account holds and the union of their permissions."""
    roles = list(Role.objects.filter(assignments__account_id=account_id).order_by("name"))
    permissions = sorted({code for role in roles for code in role.permissions})
    return AccountAuthorization(
        roles=tuple(role.name for role in roles), permissions=tuple(permissions)
    )


def get_authorization(*, application_id, account_id) -> AccountAuthorization:
    """Like get_account_authorization, but only for an account of this application."""
    account = _account_in_application(application_id, account_id)
    return get_account_authorization(account.id)


def has_permission(account_id, code: str) -> bool:
    return code.strip().lower() in get_account_authorization(account_id).permissions


def set_account_roles(
    *, application_id, account_id, role_names, actor: str = ""
) -> AccountAuthorization:
    """Make the account hold exactly these roles. Nothing changes if any name is unknown."""
    account = _account_in_application(application_id, account_id)
    names = sorted({validate_role_name(name) for name in role_names})
    if len(names) > MAX_ROLES_PER_ACCOUNT:
        raise InvalidRoleDefinition(f"An account can hold at most {MAX_ROLES_PER_ACCOUNT} roles.")
    roles = {
        role.name: role
        for role in Role.objects.filter(application_id=application_id, name__in=names)
    }
    unknown = [name for name in names if name not in roles]
    if unknown:
        raise UnknownRoles(unknown)
    with transaction.atomic():
        current = {
            assignment.role.name: assignment
            for assignment in RoleAssignment.objects.filter(account_id=account.id).select_related(
                "role"
            )
        }
        added = [name for name in names if name not in current]
        removed = [name for name in current if name not in names]
        for name in added:
            RoleAssignment.objects.create(
                account_id=account.id, role=roles[name], assigned_by=actor
            )
        for name in removed:
            current[name].delete()
    for name in added:
        record_event(
            AuditEvents.ROLE_ASSIGNED,
            actor=actor,
            application_id=application_id,
            account_id=account.id,
            metadata={"role": name},
        )
    for name in removed:
        record_event(
            AuditEvents.ROLE_REVOKED,
            actor=actor,
            application_id=application_id,
            account_id=account.id,
            metadata={"role": name},
        )
    return get_account_authorization(account.id)
