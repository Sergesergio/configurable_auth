import hashlib
import hmac


def rate_limit_key(*, secret: str, scope: str, parts) -> str:
    """A Redis key that never contains the raw email, phone number or IP address."""
    message = "\x1f".join(str(part) for part in parts).encode()
    digest = hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()
    return f"rl:{scope}:{digest}"
