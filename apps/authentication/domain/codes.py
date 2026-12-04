import hashlib
import hmac
import secrets


def generate_code(length: int) -> str:
    """A cryptographically secure numeric code, zero-padded to the requested length."""
    return str(secrets.randbelow(10**length)).zfill(length)


def compute_hash(*, key, challenge_id, application_id, purpose, kind, value, code) -> str:
    """Keyed HMAC-SHA256 binding a code to its challenge, application, purpose and target."""
    parts = [challenge_id, application_id, purpose, kind, value, code]
    message = "\x1f".join(str(part) for part in parts).encode()
    return hmac.new(key.encode(), message, hashlib.sha256).hexdigest()


def hashes_match(expected: str, actual: str) -> bool:
    return hmac.compare_digest(expected, actual)
