class InvalidAccessToken(Exception):
    """The token is malformed, forged, expired, for another audience, or its session is gone."""


class SigningKeyNotConfigured(Exception):
    """No usable signing key is configured."""
