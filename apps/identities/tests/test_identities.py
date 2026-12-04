import uuid

import pytest
from django.db import IntegrityError, transaction

from apps.accounts.public import AccountNotFound, create_account
from apps.applications.public import register_application
from apps.identities.domain.models import Identity
from apps.identities.public import IdentityAlreadyExists, IdentityKind, add_identity

pytestmark = pytest.mark.django_db


def make_account(slug):
    application = register_application(name=slug.title(), slug=slug)
    return create_account(application_id=application.id)


def test_same_email_is_allowed_in_different_applications():
    first = add_identity(
        account_id=make_account("shop").id, kind=IdentityKind.EMAIL, value="ada@example.com"
    )
    second = add_identity(
        account_id=make_account("blog").id, kind=IdentityKind.EMAIL, value="ada@example.com"
    )

    assert first.application_id != second.application_id
    assert first.value == second.value


def test_duplicate_email_in_one_application_is_rejected_even_with_different_case():
    application = register_application(name="Shop", slug="shop")
    first = create_account(application_id=application.id)
    second = create_account(application_id=application.id)
    add_identity(account_id=first.id, kind=IdentityKind.EMAIL, value="ada@example.com")

    with pytest.raises(IdentityAlreadyExists):
        add_identity(account_id=second.id, kind=IdentityKind.EMAIL, value="ADA@example.com")


def test_one_account_can_hold_an_email_and_a_phone_identity():
    account = make_account("shop")

    add_identity(account_id=account.id, kind=IdentityKind.EMAIL, value="ada@example.com")
    add_identity(account_id=account.id, kind=IdentityKind.PHONE, value="+1 650 253 2222")

    assert Identity.objects.filter(account_id=account.id).count() == 2


def test_identity_inherits_the_accounts_application():
    account = make_account("shop")

    identity = add_identity(account_id=account.id, kind=IdentityKind.EMAIL, value="a@example.com")

    assert identity.application_id == account.application_id


def test_unknown_account_is_rejected():
    with pytest.raises(AccountNotFound):
        add_identity(account_id=uuid.uuid4(), kind=IdentityKind.EMAIL, value="a@example.com")


def test_database_enforces_uniqueness_even_when_the_service_is_bypassed():
    application = register_application(name="Shop", slug="shop")
    first = create_account(application_id=application.id)
    second = create_account(application_id=application.id)
    row = {"application_id": application.id, "kind": "email", "value": "ada@example.com"}
    Identity.objects.create(account_id=first.id, **row)

    with pytest.raises(IntegrityError), transaction.atomic():
        Identity.objects.create(account_id=second.id, **row)
