import pytest

from apps.identities.domain.normalization import normalize
from apps.identities.public import InvalidIdentityValue


def test_email_is_trimmed_and_lowercased():
    assert normalize("email", "  Ada@Example.COM ") == ("email", "ada@example.com")


def test_invalid_email_is_rejected():
    with pytest.raises(InvalidIdentityValue):
        normalize("email", "not-an-email")


def test_phone_is_stored_as_e164():
    assert normalize("phone", "+1 650-253-2222") == ("phone", "+16502532222")


def test_phone_without_country_code_is_rejected():
    with pytest.raises(InvalidIdentityValue):
        normalize("phone", "6502532222")


def test_invalid_phone_and_unknown_kind_are_rejected():
    with pytest.raises(InvalidIdentityValue):
        normalize("phone", "+120012301")
    with pytest.raises(InvalidIdentityValue):
        normalize("fax", "+16502532222")
