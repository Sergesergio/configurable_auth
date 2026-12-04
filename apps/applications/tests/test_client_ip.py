from types import SimpleNamespace

from django.test import RequestFactory

from apps.applications.api.client_ip import get_client_ip


def make_request(*, secret=False, forwarded=None, declared=None, remote="10.0.0.1"):
    extra = {"REMOTE_ADDR": remote}
    if forwarded is not None:
        extra["HTTP_X_FORWARDED_FOR"] = forwarded
    if declared is not None:
        extra["HTTP_X_END_USER_IP"] = declared
    request = RequestFactory().get("/v1/whoami", **extra)
    request.user = SimpleNamespace(is_secret=secret)
    return request


def test_without_proxies_the_socket_address_is_used(settings):
    settings.TRUSTED_PROXY_COUNT = 0

    assert get_client_ip(make_request(forwarded="203.0.113.5")) == "10.0.0.1"


def test_with_one_trusted_proxy_the_rightmost_forwarded_address_is_used(settings):
    settings.TRUSTED_PROXY_COUNT = 1

    request = make_request(forwarded="9.9.9.9, 203.0.113.7")

    assert get_client_ip(request) == "203.0.113.7"


def test_a_missing_or_too_short_forwarded_header_falls_back_to_the_socket_address(settings):
    settings.TRUSTED_PROXY_COUNT = 2

    assert get_client_ip(make_request()) == "10.0.0.1"
    assert get_client_ip(make_request(forwarded="203.0.113.7")) == "10.0.0.1"


def test_secret_keys_may_declare_the_end_users_ip(settings):
    settings.TRUSTED_PROXY_COUNT = 0

    assert get_client_ip(make_request(secret=True, declared="198.51.100.9")) == "198.51.100.9"


def test_publishable_keys_cannot_declare_an_ip(settings):
    settings.TRUSTED_PROXY_COUNT = 0

    assert get_client_ip(make_request(secret=False, declared="198.51.100.9")) == "10.0.0.1"


def test_an_invalid_declared_ip_is_ignored(settings):
    settings.TRUSTED_PROXY_COUNT = 0

    assert get_client_ip(make_request(secret=True, declared="not-an-ip")) == "10.0.0.1"
