import pytest
from django.db import IntegrityError, transaction

from apps.applications.public import (
    ApplicationNotFound,
    get_active_application,
    register_application,
)

pytestmark = pytest.mark.django_db


def test_register_application_creates_an_active_application():
    application = register_application(name="Shop", slug="shop")

    assert application.is_active
    assert get_active_application(application.id) == application


def test_application_name_and_slug_are_unique():
    register_application(name="Shop", slug="shop")

    with pytest.raises(IntegrityError), transaction.atomic():
        register_application(name="Shop", slug="shop-2")
    with pytest.raises(IntegrityError), transaction.atomic():
        register_application(name="Shop 2", slug="shop")


def test_inactive_application_is_not_found():
    application = register_application(name="Shop", slug="shop")
    application.is_active = False
    application.save()

    with pytest.raises(ApplicationNotFound):
        get_active_application(application.id)
