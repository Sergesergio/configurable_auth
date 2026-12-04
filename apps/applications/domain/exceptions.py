class ApplicationNotFound(Exception):
    """Raised when an active application with the given id does not exist."""


class InvalidApiKey(Exception):
    """The API key is malformed, unknown, wrong, expired, revoked or its application is inactive."""
