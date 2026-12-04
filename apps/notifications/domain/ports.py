from typing import Protocol

from apps.notifications.domain.messages import EmailMessage, SmsMessage


class EmailSender(Protocol):
    def send(self, message: EmailMessage) -> None: ...


class SmsSender(Protocol):
    def send(self, message: SmsMessage) -> None: ...
