from apps.accounts.domain.exceptions import AccountNotFound
from apps.accounts.domain.models import Account
from apps.applications.public import get_active_application
from apps.audit.public import AuditEvents, record_event, scrub_account_events


def create_account(*, application_id) -> Account:
    application = get_active_application(application_id)
    return Account.objects.create(application=application)


def get_account(account_id) -> Account:
    try:
        return Account.objects.get(pk=account_id)
    except Account.DoesNotExist as exc:
        raise AccountNotFound(str(account_id)) from exc


def get_account_in_application(*, application_id, account_id) -> Account:
    """The account, but only if it belongs to the application; otherwise it does not exist."""
    account = get_account(account_id)
    if str(account.application_id) != str(application_id):
        raise AccountNotFound(str(account_id))
    return account


def set_account_status(*, application_id, account_id, active: bool, actor: str = "") -> Account:
    """Disable or re-enable an account. A disabled account has no usable sessions at once."""
    account = get_account_in_application(application_id=application_id, account_id=account_id)
    wanted = Account.Status.ACTIVE if active else Account.Status.DISABLED
    if account.status != wanted:
        account.status = wanted
        account.save(update_fields=["status", "updated_at"])
        record_event(
            AuditEvents.ACCOUNT_ENABLED if active else AuditEvents.ACCOUNT_DISABLED,
            actor=actor,
            application_id=account.application_id,
            account_id=account.id,
        )
    return account


def delete_account(*, application_id, account_id, actor: str = "") -> None:
    """Erase an account. Its identities, sessions, tokens and role assignments go with it
    (database cascades), and the personal data in its audit events is scrubbed."""
    account = get_account_in_application(application_id=application_id, account_id=account_id)
    erased_id, erased_application = account.id, account.application_id
    account.delete()
    scrub_account_events(erased_id)
    record_event(
        AuditEvents.ACCOUNT_ERASED,
        actor=actor,
        application_id=erased_application,
        account_id=erased_id,
    )
