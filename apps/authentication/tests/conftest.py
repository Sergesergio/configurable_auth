import pytest

from apps.authentication.tests.fakes import InMemoryRateLimiter


@pytest.fixture(autouse=True)
def in_memory_rate_limiter(settings):
    settings.RATE_LIMITER = "apps.authentication.tests.fakes.InMemoryRateLimiter"
    InMemoryRateLimiter.reset()
