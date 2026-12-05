import pytest

from apps.accounts.public import create_account
from apps.applications.public import register_application
from apps.identities.public import IdentityKind, add_identity, identity_exists

pytestmark = pytest.mark.django_db


def make_identity(slug="shop", value="ada@example.com"):
    application = register_application(name=slug.title(), slug=slug)
    account = create_account(application_id=application.id)
    add_identity(account_id=account.id, kind=IdentityKind.EMAIL, value=value)
    return application


def test_a_registered_identity_exists_even_with_different_case():
    application = make_identity()
    assert identity_exists(application_id=application.id, kind="email", value="ADA@example.com")


def test_an_unknown_identity_does_not_exist():
    application = make_identity()
    assert not identity_exists(application_id=application.id, kind="email", value="x@example.com")


def test_an_identity_does_not_exist_in_another_application():
    make_identity()
    other = register_application(name="Blog", slug="blog")
    assert not identity_exists(application_id=other.id, kind="email", value="ada@example.com")
