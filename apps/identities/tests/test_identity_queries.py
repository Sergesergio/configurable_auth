import pytest

from apps.accounts.public import create_account
from apps.applications.public import register_application
from apps.identities.public import add_verified_identity, list_identities

pytestmark = pytest.mark.django_db


def make_account():
    application = register_application(name="Shop", slug="shop")
    return create_account(application_id=application.id)


def test_identities_are_listed_oldest_first_and_only_for_their_account():
    account = make_account()
    add_verified_identity(account_id=account.id, kind="email", value="a@example.com")
    add_verified_identity(account_id=account.id, kind="phone", value="+1 650 253 2222")
    other = create_account(application_id=account.application_id)
    add_verified_identity(account_id=other.id, kind="email", value="b@example.com")

    values = [identity.value for identity in list_identities(account.id)]

    assert values == ["a@example.com", "+16502532222"]


def test_an_account_without_identities_has_an_empty_list():
    assert list_identities(make_account().id) == []
