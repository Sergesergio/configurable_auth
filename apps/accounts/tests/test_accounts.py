import uuid

import pytest
from django.db.models import ProtectedError

from apps.accounts.public import create_account
from apps.applications.public import ApplicationNotFound, register_application

pytestmark = pytest.mark.django_db


def test_create_account_belongs_to_its_application():
    application = register_application(name="Shop", slug="shop")

    account = create_account(application_id=application.id)

    assert account.application_id == application.id
    assert account.status == "active"


def test_create_account_in_unknown_application_fails():
    with pytest.raises(ApplicationNotFound):
        create_account(application_id=uuid.uuid4())


def test_application_with_accounts_cannot_be_deleted():
    application = register_application(name="Shop", slug="shop")
    create_account(application_id=application.id)

    with pytest.raises(ProtectedError):
        application.delete()
