import base64
import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")

DEBUG = False

ALLOWED_HOSTS = []

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "apps.accounts",
    "apps.authentication",
    "apps.identities",
    "apps.applications",
    "apps.tokens",
    "apps.sessions",
    "apps.authorization",
    "apps.tenants",
    "apps.notifications",
    "apps.audit",
    "apps.operators",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.applications.api.cors.ApiCorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "configurable_auth"),
        "USER": os.environ.get("POSTGRES_USER", "auth_user"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
        "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": 60,
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.environ.get("TIME_ZONE", "UTC")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.applications.api.authentication.ApiKeyAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
}

SPECTACULAR_SETTINGS = {
    "ENUM_NAME_OVERRIDES": {"KeyKindEnum": ["publishable", "secret"]},
    "TITLE": "Configurable Authentication API",
    "DESCRIPTION": "Reusable authentication service for multiple applications.",
    "VERSION": "0.1.0",
}

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

CELERY_BROKER_URL = os.environ.get(
    "CELERY_BROKER_URL",
    "redis://localhost:6379/1",
)
CELERY_RESULT_BACKEND = os.environ.get(
    "CELERY_RESULT_BACKEND",
    "redis://localhost:6379/2",
)


LOG_LEVEL = os.environ.get("DJANGO_LOG_LEVEL", "INFO")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": LOG_LEVEL,
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
    },
}

AUTH_USER_MODEL = "operators.Operator"


EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.environ.get("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "true").lower() == "true"
EMAIL_USE_SSL = os.environ.get("EMAIL_USE_SSL", "false").lower() == "true"
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "no-reply@localhost")

NOTIFICATIONS_EMAIL_SENDER = "apps.notifications.infrastructure.email.SmtpEmailSender"
NOTIFICATIONS_SMS_SENDER = "apps.notifications.infrastructure.sms.NotConfiguredSmsSender"


OTP_HMAC_KEY = os.environ.get("OTP_HMAC_KEY", "")
OTP_LENGTH = 6
OTP_TTL_SECONDS = 600
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 60

RATE_LIMITER = "apps.authentication.infrastructure.rate_limit.RedisRateLimiter"
OTP_IDENTITY_LIMIT = 5
OTP_IDENTITY_WINDOW_SECONDS = 3600
OTP_IP_LIMIT = 20
OTP_IP_WINDOW_SECONDS = 3600
OTP_APP_LIMIT = 1000  # codes per application per window
OTP_APP_WINDOW_SECONDS = 3600

API_KEY_HMAC_KEY = os.environ.get("API_KEY_HMAC_KEY", "")
TRUSTED_PROXY_COUNT = int(os.environ.get("TRUSTED_PROXY_COUNT", "0"))
MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"

# JWT signing (ES256). The private key is a base64-encoded PEM; create one with
# `python manage.py generate_jwt_key`.
_jwt_key_b64 = os.environ.get("JWT_PRIVATE_KEY_B64", "")
JWT_PRIVATE_KEY_PEM = base64.b64decode(_jwt_key_b64).decode() if _jwt_key_b64 else ""
JWT_KEY_ID = os.environ.get("JWT_KEY_ID", "key-1")
JWT_ISSUER = os.environ.get("JWT_ISSUER", "configurable-auth")
JWT_ACCESS_TTL_SECONDS = 600
# Public JWKs of retired signing keys, published until the tokens they signed have expired.
JWT_RETIRED_PUBLIC_JWKS = json.loads(os.environ.get("JWT_RETIRED_PUBLIC_JWKS", "[]"))


# Refresh tokens: opaque, valid for 30 days, rotated on every use.
REFRESH_TOKEN_TTL_SECONDS = 30 * 24 * 3600
REFRESH_IP_LIMIT = 600  # refresh and sign-out calls per client IP per window
REFRESH_IP_WINDOW_SECONDS = 3600


# Code verification (registration and login): attempts per client IP per window.
VERIFY_IP_LIMIT = 300
VERIFY_IP_WINDOW_SECONDS = 3600

# Housekeeping: how long to keep things, and when the clean-up jobs run.
AUDIT_RETENTION_DAYS = 90
OTP_PURGE_AFTER_DAYS = 1
REFRESH_PURGE_AFTER_DAYS = 7
CELERY_BEAT_SCHEDULE = {
    "purge-expired-otp-challenges": {
        "task": "authentication.purge_expired_otp_challenges",
        "schedule": 6 * 3600.0,
    },
    "purge-expired-refresh-tokens": {
        "task": "tokens.purge_expired_refresh_tokens",
        "schedule": 6 * 3600.0,
    },
    "purge-old-audit-events": {
        "task": "audit.purge_old_events",
        "schedule": 24 * 3600.0,
    },
}

# Sign-in methods, tried by identity kind. To add one, write a class that follows
# apps.authentication.domain.methods.AuthMethod and list it here.
AUTH_METHODS = [
    "apps.authentication.application.otp_methods.EmailOtpMethod",
    "apps.authentication.application.otp_methods.PhoneOtpMethod",
]

# The application whose SECRET key may register tenants (POST /v1/tenants). Empty switches it off.
PLATFORM_APPLICATION_ID = os.environ.get("PLATFORM_APPLICATION_ID", "")

# --- Swagger UI and the OpenAPI schema ---
# Grouping, errors and examples come from config/openapi.py.
SPECTACULAR_SETTINGS = globals().get("SPECTACULAR_SETTINGS") or {}
SPECTACULAR_SETTINGS.setdefault("TITLE", "Configurable Auth Service")
SPECTACULAR_SETTINGS.setdefault("VERSION", "1.0.0")
SPECTACULAR_SETTINGS["SERVE_INCLUDE_SCHEMA"] = False  # the schema endpoint is not an API operation
SPECTACULAR_SETTINGS["DESCRIPTION"] = (
    "Passwordless authentication for many isolated applications (tenants).\n\n"
    "**Trying it out:** press **Authorize** and enter what the endpoint needs. "
    "Browser and mobile calls use a "
    "*publishable* API key (header `X-API-Key`). Server calls use a *secret* API key. "
    "Calls for a signed-in user "
    "use the access token as a *Bearer* token. "
    "Then open an endpoint, press **Try it out** and **Execute**.\n\n"
    "A typical journey: ask for a code (`registration/otp` or `login/otp`), "
    "confirm it (`.../verify`), then use the "
    "returned access token, and refresh it with `token/refresh` before it expires (10 minutes)."
)
SPECTACULAR_SETTINGS["POSTPROCESSING_HOOKS"] = [
    "drf_spectacular.hooks.postprocess_schema_enums",
    "config.openapi.polish_schema",
]
SPECTACULAR_SETTINGS["SWAGGER_UI_SETTINGS"] = {
    "deepLinking": True,
    "persistAuthorization": True,
    "displayRequestDuration": True,
    "filter": True,
    "tryItOutEnabled": True,
    "docExpansion": "list",
}
