from django.conf import settings
from django.core.mail import EmailMessage as DjangoEmailMessage

from apps.notifications.domain.exceptions import DeliveryFailed
from apps.notifications.domain.messages import EmailMessage


class SmtpEmailSender:
    """Sends email through the SMTP settings (Mailpit locally, any SMTP provider in production)."""

    def send(self, message: EmailMessage) -> None:
        email = DjangoEmailMessage(
            subject=message.subject,
            body=message.body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[message.to],
        )
        try:
            email.send(fail_silently=False)
        except OSError as exc:
            raise DeliveryFailed("Email delivery failed.") from exc
