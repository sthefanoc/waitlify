"""Django settings for the Waitlify API.

Configuration is read from environment variables, optionally loaded from the
repository-root ``.env`` file. Required: ``DJANGO_SECRET_KEY`` and ``DATABASE_URL``.
"""

from pathlib import Path

import environ
from celery.schedules import crontab

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BASE_DIR.parent.parent

env = environ.Env()
ENV_FILE = REPO_ROOT / ".env"
if ENV_FILE.exists():
    environ.Env.read_env(ENV_FILE)

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["127.0.0.1", "localhost"])
CSRF_TRUSTED_ORIGINS = env.list(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    default=[],
)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "modules.accounts",
    "modules.campaigns",
    "modules.questionnaires",
    "modules.health",
    "modules.leads",
    "modules.notifications",
    "modules.payments",
    "modules.billing",
]

MIDDLEWARE = [
    "modules.campaigns.routing.PublicHosts",
    "django.middleware.security.SecurityMiddleware",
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

DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DJANGO_CONN_MAX_AGE", default=60)

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

SECURE_COOKIES = env.bool("DJANGO_SECURE_COOKIES", default=not DEBUG)
SESSION_COOKIE_SECURE = SECURE_COOKIES
CSRF_COOKIE_SECURE = SECURE_COOKIES
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True

# Trusted frontend origin used to build links in outgoing email (for example
# ``{FRONTEND_URL}/reset-password/:uid/:token``). Never derived from the request Host.
FRONTEND_URL = env("DJANGO_FRONTEND_URL", default="http://127.0.0.1:5173")

PASSWORD_RESET_TIMEOUT = env.int("DJANGO_PASSWORD_RESET_TIMEOUT", default=60 * 60)

# Local SMTP terminates at Mailpit.
EMAIL_BACKEND = env("DJANGO_EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend")
EMAIL_FILE_PATH = env("DJANGO_EMAIL_FILE_PATH", default=str(BASE_DIR / "var" / "emails"))
DEFAULT_FROM_EMAIL = env("DJANGO_DEFAULT_FROM_EMAIL", default="Waitlify <no-reply@localhost>")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Client IP for throttling comes from REMOTE_ADDR unless trusted proxies are declared.
    # Leaving this as None would let clients spoof X-Forwarded-For to evade throttles.
    "NUM_PROXIES": env.int("DJANGO_NUM_PROXIES", default=0),
    "DEFAULT_THROTTLE_RATES": {
        "auth_register": "5/hour",
        "auth_login": "10/min",
        "auth_login_email": "20/hour",
        "auth_password_change": "10/hour",
        "auth_password_reset": "5/hour",
        "auth_password_reset_email": "3/hour",
        "auth_password_reset_confirm": "10/hour",
    },
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Waitlify API",
    "DESCRIPTION": "HTTP API for Waitlify. Endpoints require session authentication "
    "unless documented otherwise.",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # Explicit public exception: the schema and docs describe the API but expose no data.
    "SERVE_PERMISSIONS": ["rest_framework.permissions.AllowAny"],
    "COMPONENT_SPLIT_REQUEST": True,
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"json": {"()": "config.logging.JsonFormatter"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "json"}},
    "root": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL", default="INFO")},
}

EMAIL_HOST = env("EMAIL_HOST", default="127.0.0.1")
EMAIL_PORT = env.int("EMAIL_PORT", default=51025)
EMAIL_TIMEOUT = 5
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=False)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env("CACHE_URL", default="redis://127.0.0.1:56380/0"),
    }
}
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://127.0.0.1:56379/0")
CELERY_TASK_IGNORE_RESULT = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_BEAT_SCHEDULE = {
    "outbox": {"task": "mail.drain", "schedule": 10.0, "options": {"expires": 30}},
    "retention": {"task": "mail.purge", "schedule": crontab(hour=3, minute=0)},
}

STRIPE_SECRET_KEY = env("STRIPE_SECRET_KEY", default="")
STRIPE_WEBHOOK_SECRET = env("STRIPE_WEBHOOK_SECRET", default="")
LOGGING["loggers"] = {"stripe": {"handlers": [], "propagate": False, "level": 60}}
CELERY_BEAT_SCHEDULE["payments"] = {
    "task": "payments.reconcile",
    "schedule": 30.0,
    "options": {"expires": 30},
}

BILLING_PRICE_ID = env("BILLING_PRICE_ID", default="")
BILLING_WEBHOOK_SECRET = env("BILLING_WEBHOOK_SECRET", default="")
CELERY_BEAT_SCHEDULE["billing"] = {"task": "billing.scan", "schedule": 900}

CAMPAIGN_ZONE = env("CAMPAIGN_ZONE", default="pages.localhost").lower()
CAMPAIGN_BUILD = BASE_DIR.parent / "web" / "dist"
CELERY_BEAT_SCHEDULE["domains"] = {"task": "domains.scan", "schedule": 300}

if env.bool("DJANGO_PRODUCTION", default=False):
    from django.core.exceptions import ImproperlyConfigured

    if (
        DEBUG
        or not SECURE_COOKIES
        or len(SECRET_KEY) < 50
        or "https://" + ALLOWED_HOSTS[0] != FRONTEND_URL
        or len(ALLOWED_HOSTS) != 1
        or CSRF_TRUSTED_ORIGINS
        or not EMAIL_USE_TLS
    ):
        raise ImproperlyConfigured("Invalid production origin, cookies, SMTP or secret settings")
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 86400
    SECURE_REFERRER_POLICY = "no-referrer"
    REST_FRAMEWORK["NUM_PROXIES"] = 1
    SESSION_COOKIE_NAME = "__Host-sessionid"
    CSRF_COOKIE_NAME = "__Host-csrftoken"
    LOGGING["loggers"]["django"] = {"handlers": ["console"], "propagate": False}
    LOGGING["loggers"]["django.server"] = {"handlers": ["console"], "propagate": False}
    CELERY_WORKER_HIJACK_ROOT_LOGGER = False
    MIDDLEWARE.insert(0, "config.operations.Telemetry")
DATABASES["default"].setdefault("OPTIONS", {}).setdefault("connect_timeout", 3)
