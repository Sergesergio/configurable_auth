from datetime import timedelta

import pytest
from django.utils import timezone

from apps.tokens.application.housekeeping import purge_expired_refresh_tokens
from apps.tokens.domain.models import RefreshToken
from apps.tokens.public import start_session_tokens
from apps.tokens.tests.helpers import make_account

pytestmark = pytest.mark.django_db


def make_token(account, *, expires_in):
    pair = start_session_tokens(account_id=account.id)
    RefreshToken.objects.filter(session_id=pair.session_id).update(
        expires_at=timezone.now() + expires_in
    )
    return pair


def test_only_long_expired_refresh_tokens_are_purged():
    account = make_account()
    make_token(account, expires_in=-timedelta(days=8))
    make_token(account, expires_in=-timedelta(days=3))
    make_token(account, expires_in=timedelta(days=20))

    assert purge_expired_refresh_tokens() == 1

    assert RefreshToken.objects.count() == 2


def test_purging_refresh_tokens_works_in_batches():
    account = make_account()
    for _ in range(5):
        make_token(account, expires_in=-timedelta(days=8))

    assert purge_expired_refresh_tokens(batch_size=2) == 5

    assert RefreshToken.objects.count() == 0
