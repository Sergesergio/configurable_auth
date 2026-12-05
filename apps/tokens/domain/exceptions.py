class InvalidAccessToken(Exception):
    """The token is malformed, forged, expired, for another audience, or its session is gone."""


class SigningKeyNotConfigured(Exception):
    """No usable signing key is configured."""


class InvalidRefreshToken(Exception):
    """The refresh token is unknown, expired, already used, revoked, or for another application."""
