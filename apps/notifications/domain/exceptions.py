class DeliveryFailed(Exception):
    """The provider could not deliver the message."""


class SmsProviderNotConfigured(Exception):
    """No SMS provider has been configured for this environment."""
