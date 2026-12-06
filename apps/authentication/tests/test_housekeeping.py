from datetime import timedelta

import pytest
from django.utils import timezone

from apps.applications.public import register_application
from apps.authentication.application.housekeeping import purge_expired_challenges
from apps.authentication.domain.models import OtpChallenge

pytestmark = pytest.mark.django_db


def make_challenge(application, *, expires_in):
    return OtpChallenge.objects.create(
        application_id=application.id,
        kind="email",
        value="ada@example.com",
        purpose="login",
        code_hash="x" * 64,
        expires_at=timezone.now() + expires_in,
    )


def test_only_long_expired_codes_are_purged():
    application = register_application(name="Shop", slug="shop")
    make_challenge(application, expires_in=-timedelta(days=3))
    make_challenge(application, expires_in=-timedelta(hours=1))
    make_challenge(application, expires_in=timedelta(minutes=5))

    assert purge_expired_challenges() == 1

    assert OtpChallenge.objects.count() == 2


def test_purging_works_in_batches():
    application = register_application(name="Shop", slug="shop")
    for _ in range(5):
        make_challenge(application, expires_in=-timedelta(days=3))

    assert purge_expired_challenges(batch_size=2) == 5

    assert OtpChallenge.objects.count() == 0
