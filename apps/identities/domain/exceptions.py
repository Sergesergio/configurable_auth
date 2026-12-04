class InvalidIdentityValue(Exception):
    """The identity value (or kind) is not acceptable."""


class IdentityAlreadyExists(Exception):
    """The same identity already exists within this application."""
