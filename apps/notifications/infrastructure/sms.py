import logging

from apps.notifications.domain.exceptions import SmsProviderNotConfigured
from apps.notifications.domain.messages import SmsMessage

logger = logging.getLogger(__name__)


class NotConfiguredSmsSender:
    """Default: no SMS provider yet, so fail loudly instead of pretending to send."""

    def send(self, message: SmsMessage) -> None:
        raise SmsProviderNotConfigured("No SMS provider is configured.")


class ConsoleSmsSender:
    """Development only: logs the message instead of sending it."""

    def send(self, message: SmsMessage) -> None:
        logger.info("SMS to %s (not sent, development only): %s", message.to, message.body)
