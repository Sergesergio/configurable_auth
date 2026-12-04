from apps.accounts.domain.models import Account
from apps.applications.public import get_active_application


def create_account(*, application_id) -> Account:
    application = get_active_application(application_id)
    return Account.objects.create(application=application)
