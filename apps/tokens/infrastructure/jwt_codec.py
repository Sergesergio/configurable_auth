import json
from functools import lru_cache

import jwt
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.conf import settings
from jwt.algorithms import ECAlgorithm

from apps.tokens.domain.exceptions import InvalidAccessToken, SigningKeyNotConfigured

ALGORITHM = "ES256"
REQUIRED_CLAIMS = ["exp", "iat", "iss", "sub", "aud", "jti", "sid"]


def generate_private_key_pem() -> str:
    key = ec.generate_private_key(ec.SECP256R1())
    return key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()


@lru_cache(maxsize=8)
def _parse_private_key(pem: str):
    try:
        key = serialization.load_pem_private_key(pem.encode(), password=None)
    except (ValueError, TypeError, UnsupportedAlgorithm) as exc:
        raise SigningKeyNotConfigured("JWT_PRIVATE_KEY_B64 is not a valid PEM key.") from exc
    if not (isinstance(key, ec.EllipticCurvePrivateKey) and isinstance(key.curve, ec.SECP256R1)):
        raise SigningKeyNotConfigured("The signing key must be an EC P-256 private key.")
    return key


def _private_key():
    pem = settings.JWT_PRIVATE_KEY_PEM
    if not pem:
        raise SigningKeyNotConfigured(
            "JWT_PRIVATE_KEY_B64 is not configured. Run: python manage.py generate_jwt_key"
        )
    return _parse_private_key(pem)


def encode(payload: dict) -> str:
    return jwt.encode(
        payload, _private_key(), algorithm=ALGORITHM, headers={"kid": settings.JWT_KEY_ID}
    )


def public_jwks() -> dict:
    """The public keys integrators use to verify tokens: the current key plus retired ones."""
    current = ECAlgorithm.to_jwk(_private_key().public_key(), as_dict=True)
    current.update({"kid": settings.JWT_KEY_ID, "use": "sig", "alg": ALGORITHM})
    return {"keys": [current, *settings.JWT_RETIRED_PUBLIC_JWKS]}


def _verification_key(kid):
    if kid == settings.JWT_KEY_ID:
        return _private_key().public_key()
    for jwk in settings.JWT_RETIRED_PUBLIC_JWKS:
        if jwk.get("kid") == kid:
            return ECAlgorithm.from_jwk(json.dumps(jwk))
    raise InvalidAccessToken("Unknown signing key id.")


def decode(token: str, *, audience: str | None = None) -> dict:
    """Verify signature, expiry and issuer. The audience is checked only when one is given."""
    try:
        header = jwt.get_unverified_header(token)
        key = _verification_key(header.get("kid"))
        return jwt.decode(
            token,
            key,
            algorithms=[ALGORITHM],
            issuer=settings.JWT_ISSUER,
            audience=audience,
            options={"require": REQUIRED_CLAIMS, "verify_aud": audience is not None},
        )
    except InvalidAccessToken:
        raise
    except jwt.PyJWTError as exc:
        raise InvalidAccessToken("Invalid access token.") from exc
