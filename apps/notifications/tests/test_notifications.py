import pytest

from apps.notifications.public import (
    DeliveryFailed,
    SmsProviderNotConfigured,
    send_email,
    send_sms,
)
from apps.notifications.tests.fakes import RecordingEmailSender, RecordingSmsSender


@pytest.fixture(autouse=True)
def clear_recorders():
    RecordingEmailSender.messages.clear()
    RecordingSmsSender.messages.clear()


def test_email_goes_through_the_smtp_adapter_by_default(mailoutbox):
    send_email(to="ada@example.com", subject="Hello", body="Body text")

    assert len(mailoutbox) == 1
    assert mailoutbox[0].to == ["ada@example.com"]
    assert mailoutbox[0].subject == "Hello"


def test_email_provider_is_replaceable_through_settings(settings, mailoutbox):
    settings.NOTIFICATIONS_EMAIL_SENDER = "apps.notifications.tests.fakes.RecordingEmailSender"

    send_email(to="ada@example.com", subject="Hello", body="Body text")

    assert RecordingEmailSender.messages[0].to == "ada@example.com"
    assert mailoutbox == []


def test_smtp_failures_are_reported_as_delivery_failed(settings):
    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    settings.EMAIL_HOST = "127.0.0.1"
    settings.EMAIL_PORT = 1
    settings.EMAIL_USE_TLS = False

    with pytest.raises(DeliveryFailed):
        send_email(to="ada@example.com", subject="Hello", body="Body text")


def test_sms_fails_clearly_when_no_provider_is_configured(settings):
    settings.NOTIFICATIONS_SMS_SENDER = (
        "apps.notifications.infrastructure.sms.NotConfiguredSmsSender"
    )

    with pytest.raises(SmsProviderNotConfigured):
        send_sms(to="+16502532222", body="Your code")


def test_sms_provider_is_replaceable_through_settings(settings):
    settings.NOTIFICATIONS_SMS_SENDER = "apps.notifications.tests.fakes.RecordingSmsSender"

    send_sms(to="+16502532222", body="Your code")

    assert RecordingSmsSender.messages[0].to == "+16502532222"
