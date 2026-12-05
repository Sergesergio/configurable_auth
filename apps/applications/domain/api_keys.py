import hashlib
import hmac
import secrets

# Key type tags, not credentials.
KIND_TAGS = {"publishable": "pk", "secret": "sk"}  # nosec B105
TAG_KINDS = {tag: kind for kind, tag in KIND_TAGS.items()}
PREFIX_BYTES = 6  # 12 hex characters, public identifier of a key
SECRET_BYTES = 24  # 48 hex characters, 192 bits of randomness


def generate_key(kind: str) -> tuple[str, str]:
    """Return (full_key, prefix). The full key is shown to its owner exactly once."""
    prefix = secrets.token_hex(PREFIX_BYTES)
    secret = secrets.token_hex(SECRET_BYTES)
    return f"{KIND_TAGS[kind]}_{prefix}_{secret}", prefix


def parse_key(raw: str) -> tuple[str, str]:
    """Return (kind, prefix) for a presented key, or raise ValueError."""
    parts = raw.split("_")
    if len(parts) != 3 or parts[0] not in TAG_KINDS or not parts[1] or not parts[2]:
        raise ValueError("Malformed API key.")
    return TAG_KINDS[parts[0]], parts[1]


def hash_key(*, hmac_key: str, raw: str) -> str:
    return hmac.new(hmac_key.encode(), raw.encode(), hashlib.sha256).hexdigest()


def hashes_match(expected: str, actual: str) -> bool:
    return hmac.compare_digest(expected, actual)
