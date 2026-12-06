from django.conf import settings
from django.utils.module_loading import import_string

from apps.authentication.domain.exceptions import UnknownMethod
from apps.authentication.domain.methods import AuthMethod


def _enabled_methods() -> list[AuthMethod]:
    return [import_string(path)() for path in settings.AUTH_METHODS]


def available_kinds() -> list[str]:
    """The identity kinds people can currently sign in with, in the order they are configured."""
    return [method.kind for method in _enabled_methods()]


def get_method(kind: str) -> AuthMethod:
    for method in _enabled_methods():
        if method.kind == kind:
            return method
    raise UnknownMethod(kind)
