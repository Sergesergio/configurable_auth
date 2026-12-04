from apps.accounts.domain.exceptions import AccountNotFound
from apps.accounts.domain.models import Account
from apps.applications.public import get_active_application


def create_account(*, application_id) -> Account:
    application = get_active_application(application_id)
    return Account.objects.create(application=application)


def get_account(account_id) -> Account:
    try:
        return Account.objects.get(pk=account_id)
    except Account.DoesNotExist as exc:
        raise AccountNotFound(str(account_id)) from exc
