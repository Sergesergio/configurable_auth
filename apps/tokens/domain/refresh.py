import hashlib
import secrets

TOKEN_PREFIX = "rt_"  # nosec B105 - public token prefix, not a credential


def generate_refresh_token() -> str:
    """An opaque, unguessable token (256 bits of randomness)."""
    return TOKEN_PREFIX + secrets.token_urlsafe(32)


def hash_refresh_token(raw: str) -> str:
    """Tokens carry 256 bits of entropy, so a plain SHA-256 makes a database leak useless."""
    return hashlib.sha256(raw.encode()).hexdigest()
