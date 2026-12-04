from .base import *

DEBUG = True

ALLOWED_HOSTS = [
    "localhost",
    "127.0.0.1",
    "web",
]

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.environ.get("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "1025"))
EMAIL_USE_TLS = False
EMAIL_USE_SSL = False

SECURE_SSL_REDIRECT = False

NOTIFICATIONS_SMS_SENDER = "apps.notifications.infrastructure.sms.ConsoleSmsSender"

OTP_HMAC_KEY = OTP_HMAC_KEY or "dev-only-otp-key-not-a-secret"

API_KEY_HMAC_KEY = API_KEY_HMAC_KEY or "dev-only-api-key-hmac-not-a-secret"
