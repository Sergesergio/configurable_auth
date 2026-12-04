import time
import uuid

import pytest
import redis
from django.conf import settings

from apps.authentication.domain.exceptions import RateLimiterUnavailable
from apps.authentication.infrastructure.rate_limit import RedisRateLimiter


@pytest.fixture
def client():
    connection = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
    yield connection
    connection.close()


@pytest.fixture
def limiter(client):
    prefix = f"test-{uuid.uuid4().hex}:"
    yield RedisRateLimiter(client=client, prefix=prefix)
    for key in client.scan_iter(f"{prefix}*"):
        client.delete(key)


def test_requests_are_allowed_up_to_the_limit_then_refused(limiter, client):
    results = [limiter.hit("k", 3, 60) for _ in range(5)]

    assert [r.allowed for r in results] == [True, True, True, False, False]
    assert 0 < results[-1].retry_after <= 60
    key = next(client.scan_iter(f"{limiter._prefix}k"))
    assert 0 < client.ttl(key) <= 60


def test_the_window_expires_and_requests_are_allowed_again(limiter):
    assert limiter.hit("k", 1, 1).allowed
    assert not limiter.hit("k", 1, 1).allowed

    time.sleep(1.3)

    assert limiter.hit("k", 1, 1).allowed


def test_the_limiter_fails_closed_when_redis_is_unreachable():
    broken = redis.Redis.from_url("redis://127.0.0.1:1/0", socket_connect_timeout=0.2)

    with pytest.raises(RateLimiterUnavailable):
        RedisRateLimiter(client=broken).hit("k", 3, 60)
