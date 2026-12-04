import phonenumbers
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from apps.identities.domain.exceptions import InvalidIdentityValue
from apps.identities.domain.models import Identity


def normalize_email(value: str) -> str:
    cleaned = value.strip().lower()
    try:
        validate_email(cleaned)
    except ValidationError as exc:
        raise InvalidIdentityValue("Invalid email address.") from exc
    return cleaned


def normalize_phone(value: str) -> str:
    cleaned = value.strip()
    if not cleaned.startswith("+"):
        raise InvalidIdentityValue("Phone numbers must start with '+' and a country code.")
    try:
        number = phonenumbers.parse(cleaned, None)
    except phonenumbers.NumberParseException as exc:
        raise InvalidIdentityValue("Invalid phone number.") from exc
    if not phonenumbers.is_valid_number(number):
        raise InvalidIdentityValue("Invalid phone number.")
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


def normalize(kind: str, value: str) -> tuple[str, str]:
    """Return (kind, normalized value) or raise InvalidIdentityValue."""
    try:
        kind = Identity.Kind(kind)
    except ValueError as exc:
        raise InvalidIdentityValue(f"Unknown identity kind: {kind!r}.") from exc
    if kind == Identity.Kind.EMAIL:
        return kind.value, normalize_email(value)
    return kind.value, normalize_phone(value)
