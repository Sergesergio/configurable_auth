from django.conf import settings
from django.utils.module_loading import import_string

from apps.notifications.domain.messages import EmailMessage, SmsMessage


def send_email(*, to: str, subject: str, body: str) -> None:
    sender = import_string(settings.NOTIFICATIONS_EMAIL_SENDER)()
    sender.send(EmailMessage(to=to, subject=subject, body=body))


def send_sms(*, to: str, body: str) -> None:
    sender = import_string(settings.NOTIFICATIONS_SMS_SENDER)()
    sender.send(SmsMessage(to=to, body=body))
