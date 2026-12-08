import re

from apps.tenants.domain.exceptions import InvalidTenant

SLUG = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,48}[a-z0-9])?$")
RESERVED_SLUGS = frozenset({"admin", "api", "auth", "health", "platform", "static", "v1", "www"})
KEY_KINDS = ("secret", "publishable")


def validate_name(name) -> str:
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
        raise InvalidTenant("A tenant needs a name of 1 to 100 characters.")
    return name.strip()


def validate_slug(slug) -> str:
    if not isinstance(slug, str) or not SLUG.fullmatch(slug):
        raise InvalidTenant(
            "Slugs use lowercase letters, digits and '-', start and end with a letter or digit, "
            "and have at most 50 characters."
        )
    if slug in RESERVED_SLUGS:
        raise InvalidTenant("This slug is reserved.")
    return slug


def validate_key_kind(kind) -> str:
    if kind not in KEY_KINDS:
        raise InvalidTenant("A key is either 'secret' or 'publishable'.")
    return kind
