from datetime import timedelta

import pytest
from django.utils import timezone

from apps.applications.public import (
    ApiKeyKind,
    InvalidApiKey,
    authenticate_api_key,
    create_api_key,
    register_application,
    revoke_api_key,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def application():
    return register_application(name="Shop", slug="shop")


def make_key(application, kind=ApiKeyKind.SECRET, **extra):
    return create_api_key(application_id=application.id, kind=kind, name="test", **extra)


def test_a_created_key_authenticates_and_only_its_hash_is_stored(application):
    created = make_key(application)

    assert created.key.startswith("sk_")
    assert created.api_key.key_hash != created.key
    authenticated = authenticate_api_key(created.key)
    assert authenticated.application.id == application.id
    assert authenticated.api_key.kind == "secret"


def test_publishable_keys_report_their_kind(application):
    created = make_key(application, kind=ApiKeyKind.PUBLISHABLE)

    assert created.key.startswith("pk_")
    assert authenticate_api_key(created.key).api_key.kind == "publishable"


def test_a_key_with_a_wrong_secret_is_rejected(application):
    created = make_key(application)
    last = "0" if created.key[-1] != "0" else "1"

    with pytest.raises(InvalidApiKey):
        authenticate_api_key(created.key[:-1] + last)


def test_a_revoked_key_is_rejected(application):
    created = make_key(application)
    revoke_api_key(created.api_key.id)

    with pytest.raises(InvalidApiKey):
        authenticate_api_key(created.key)


def test_an_expired_key_is_rejected(application):
    created = make_key(application, expires_at=timezone.now() - timedelta(seconds=1))

    with pytest.raises(InvalidApiKey):
        authenticate_api_key(created.key)


def test_a_key_of_an_inactive_application_is_rejected(application):
    created = make_key(application)
    application.is_active = False
    application.save()

    with pytest.raises(InvalidApiKey):
        authenticate_api_key(created.key)


def test_malformed_and_unknown_keys_are_rejected():
    for raw in ["", "garbage", "sk_" + "0" * 12 + "_" + "0" * 48]:
        with pytest.raises(InvalidApiKey):
            authenticate_api_key(raw)


def test_changing_the_hmac_key_invalidates_existing_keys(application, settings):
    created = make_key(application)
    settings.API_KEY_HMAC_KEY = "a-different-key"

    with pytest.raises(InvalidApiKey):
        authenticate_api_key(created.key)
