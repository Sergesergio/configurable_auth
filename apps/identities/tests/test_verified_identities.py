import uuid

import pytest

from apps.accounts.public import create_account
from apps.applications.public import register_application
from apps.identities.domain.models import Identity
from apps.identities.public import IdentityAlreadyExists, add_verified_identity, find_account_id

pytestmark = pytest.mark.django_db


def make_account(slug="shop"):
    application = register_application(name=slug.title(), slug=slug)
    return create_account(application_id=application.id)


def test_a_verified_identity_is_marked_verified_and_normalized():
    account = make_account()

    identity = add_verified_identity(account_id=account.id, kind="email", value="Ada@Example.COM")

    assert identity.value == "ada@example.com"
    assert Identity.objects.get(pk=identity.pk).verified_at is not None


def test_an_account_is_found_by_its_normalized_identity_within_its_application():
    account = make_account()
    add_verified_identity(account_id=account.id, kind="phone", value="+1 650 253 2222")
    other_application = register_application(name="Blog", slug="blog")

    found = find_account_id(
        application_id=account.application_id, kind="phone", value="+16502532222"
    )

    assert found == account.id
    assert (
        find_account_id(application_id=other_application.id, kind="phone", value="+16502532222")
        is None
    )
    assert find_account_id(application_id=uuid.uuid4(), kind="phone", value="+16502532222") is None


def test_adding_a_verified_identity_twice_in_one_application_conflicts():
    account = make_account()
    second = create_account(application_id=account.application_id)
    add_verified_identity(account_id=account.id, kind="email", value="ada@example.com")

    with pytest.raises(IdentityAlreadyExists):
        add_verified_identity(account_id=second.id, kind="email", value="ADA@example.com")
