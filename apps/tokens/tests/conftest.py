import pytest
from cryptography.hazmat.primitives import serialization

from apps.tokens.tests.helpers import new_key


@pytest.fixture(autouse=True)
def signing_key(settings):
    """A throwaway signing key for every token test; returns the private key object."""
    key = new_key()
    settings.JWT_PRIVATE_KEY_PEM = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    settings.JWT_KEY_ID = "test-key"
    settings.JWT_RETIRED_PUBLIC_JWKS = []
    return key
