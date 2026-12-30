"""
CARS platform settings.

All secrets and environment-specific values are read from environment variables.
See `.env.example` at the repository root for the full list.
"""
import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR.parent / ".env")
load_dotenv(BASE_DIR / ".env")


def env(key: str, default: str | None = None) -> str | None:
    return os.environ.get(key, default)


def env_bool(key: str, default: bool = False) -> bool:
    value = os.environ.get(key)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_list(key: str, default: str = "") -> list[str]:
    return [v.strip() for v in (os.environ.get(key, default) or "").split(",") if v.strip()]


DEBUG = env_bool("DJANGO_DEBUG", False)
ENVIRONMENT = env("APP_ENV", "development" if DEBUG else "production")

SECRET_KEY = env("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if DEBUG or ENVIRONMENT in {"development", "test"}:
        SECRET_KEY = "dev-only-insecure-secret-key-change-me"
    else:  # pragma: no cover - production guard
        raise RuntimeError("DJANGO_SECRET_KEY must be set in production")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,backend")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    # third party
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "corsheaders",
    "drf_spectacular",
    "channels",
    # local
    "common",
    "apps.accounts",
    "apps.audit_logs",
    "apps.customers",
    "apps.vehicles",
    "apps.services",
    "apps.maintenance",
    "apps.workshops",
    "apps.appointments",
    "apps.repairs",
    "apps.suppliers",
    "apps.catalog",
    "apps.inventory",
    "apps.procurement",
    "apps.orders",
    "apps.finance",
    "apps.subscriptions",
    "apps.notifications",
    "apps.messaging",
    "apps.reviews",
    "apps.warranties",
    "apps.promotions",
    "apps.support",
    "apps.analytics",
    "apps.administration",
    "apps.search",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "common.middleware.RequestContextMiddleware",
    "common.middleware.ApiSecurityHeadersMiddleware",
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
            ]
        },
    }
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", "cars"),
        "USER": env("POSTGRES_USER", ""),
        "PASSWORD": env("POSTGRES_PASSWORD", ""),
        "HOST": env("POSTGRES_HOST", "localhost"),
        "PORT": env("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": int(env("POSTGRES_CONN_MAX_AGE", "60")),
        "ATOMIC_REQUESTS": False,
    }
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fa"
TIME_ZONE = "Asia/Tehran"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(env("MEDIA_ROOT", str(BASE_DIR / "media")))
STORAGES = {
    "default": {"BACKEND": env("STORAGE_BACKEND", "django.core.files.storage.FileSystemStorage")},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Uploads
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
UPLOAD_MAX_SIZE_BYTES = int(env("UPLOAD_MAX_SIZE_BYTES", str(8 * 1024 * 1024)))

# Cache / Redis
REDIS_URL = env("REDIS_URL", "redis://localhost:6379/0")
if env_bool("USE_REDIS_CACHE", True):
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": REDIS_URL,
            "OPTIONS": {"CLIENT_CLASS": "django_redis.client.DefaultClient", "IGNORE_EXCEPTIONS": True},
            "KEY_PREFIX": "cars",
        }
    }
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

CHANNEL_LAYERS = (
    {"default": {"BACKEND": "channels_redis.core.RedisChannelLayer", "CONFIG": {"hosts": [REDIS_URL]}}}
    if env_bool("USE_REDIS_CHANNELS", True)
    else {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
)

# Number of reverse proxies in front of Django (Nginx in Docker = 1). 0 = trust only REMOTE_ADDR.
# Must match the real deployment, otherwise clients can spoof their IP and bypass rate limits.
TRUSTED_PROXY_COUNT = int(env("TRUSTED_PROXY_COUNT", "0"))

# REST framework
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ("rest_framework_simplejwt.authentication.JWTAuthentication",),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_PAGINATION_CLASS": "common.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "common.exceptions.api_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ),
    "NUM_PROXIES": TRUSTED_PROXY_COUNT,  # 0 = ignore X-Forwarded-For (None would trust it blindly)
    "DEFAULT_THROTTLE_RATES": {
        "anon": env("THROTTLE_ANON", "120/min"),
        "user": env("THROTTLE_USER", "600/min"),
        "otp": env("THROTTLE_OTP", "5/min"),
        "login": env("THROTTLE_LOGIN", "10/min"),
        "otp_verify": env("THROTTLE_OTP_VERIFY", "10/min"),
        "coupon": env("THROTTLE_COUPON", "20/min"),
        "payment_verify": env("THROTTLE_PAYMENT_VERIFY", "30/min"),
        "consent": env("THROTTLE_CONSENT", "10/min"),
        "ws_ticket": env("THROTTLE_WS_TICKET", "30/min"),
        "mfa": env("THROTTLE_MFA", "10/min"),
    },
    "DATETIME_FORMAT": "iso-8601",
    "COERCE_DECIMAL_TO_STRING": False,
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(env("JWT_ACCESS_MINUTES", "15"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(env("JWT_REFRESH_DAYS", "14"))),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "CARS API",
    "DESCRIPTION": "API پلتفرم یکپارچه خدمات خودرو و بازار قطعات یدکی CARS",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": r"/api/v1",
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_GENERATE_CHOICE_DESCRIPTION": False,
    "DISABLE_ERRORS_AND_WARNINGS": True,
}

# CORS / CSRF
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", "http://localhost:3000,http://localhost")

# Security headers
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"
SESSION_COOKIE_HTTPONLY = True
if not DEBUG and ENVIRONMENT == "production":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = env_bool("SECURE_COOKIES", True)
    CSRF_COOKIE_SECURE = env_bool("SECURE_COOKIES", True)
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", False)
    SECURE_HSTS_SECONDS = int(env("SECURE_HSTS_SECONDS", "0"))  # enable (e.g. 31536000) only once the whole site is served over HTTPS
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("SECURE_HSTS_INCLUDE_SUBDOMAINS", False)
    SECURE_HSTS_PRELOAD = env_bool("SECURE_HSTS_PRELOAD", False)
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

# Attack-surface switches: interactive API docs and Django admin are off in production unless explicitly enabled.
API_DOCS_ENABLED = env_bool("API_DOCS_ENABLED", DEBUG or ENVIRONMENT in {"development", "test"})
DJANGO_ADMIN_ENABLED = env_bool("DJANGO_ADMIN_ENABLED", DEBUG or ENVIRONMENT in {"development", "test"})
DJANGO_ADMIN_URL = (env("DJANGO_ADMIN_URL", "django-admin/") or "django-admin/").strip("/") + "/"

# Brute-force protection beyond per-IP throttling: failed password logins are counted per phone number.
LOGIN_MAX_FAILURES = int(env("LOGIN_MAX_FAILURES", "5"))
LOGIN_LOCKOUT_SECONDS = int(env("LOGIN_LOCKOUT_SECONDS", "900"))
WS_TICKET_TTL_SECONDS = 30

# Two-factor authentication (TOTP) for staff. Disable only for local smoke tests: MFA_ENFORCED=false.
MFA_ENFORCED = env_bool("MFA_ENFORCED", True)
MFA_REQUIRED_ROLES = tuple(env_list("MFA_REQUIRED_ROLES", "admin,support"))
MFA_ISSUER = env("MFA_ISSUER", "CARS")
MFA_TOKEN_TTL_SECONDS = int(env("MFA_TOKEN_TTL_SECONDS", "300"))
MFA_ENCRYPTION_KEY = env("MFA_ENCRYPTION_KEY", "")  # optional dedicated key for authenticator secrets (defaults to one derived from SECRET_KEY)

# Celery
CELERY_BROKER_URL = env("CELERY_BROKER_URL", REDIS_URL)
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", REDIS_URL)
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", False)
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_SOFT_TIME_LIMIT = 300

# Business configuration (non-secret defaults; editable at runtime via PlatformSetting)
CURRENCY = "IRT"  # Toman, stored as integer
OTP_LENGTH = 6
OTP_TTL_SECONDS = int(env("OTP_TTL_SECONDS", "120"))
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = int(env("OTP_RESEND_COOLDOWN_SECONDS", "60"))
OTP_DEBUG_RETURN = env_bool("OTP_DEBUG_RETURN", DEBUG)  # never enable in production
if ENVIRONMENT == "production":
    OTP_DEBUG_RETURN = False

# Provider selection (secrets stay in env vars)
SMS_PROVIDER = env("SMS_PROVIDER", "console")  # console | kavenegar
KAVENEGAR_API_KEY = env("KAVENEGAR_API_KEY", "")
KAVENEGAR_SENDER = env("KAVENEGAR_SENDER", "")
PAYMENT_PROVIDER = env("PAYMENT_PROVIDER", "sandbox")  # sandbox | zarinpal
PAYMENT_SANDBOX_ALLOWED = env_bool("PAYMENT_SANDBOX_ALLOWED", ENVIRONMENT != "production")
ZARINPAL_MERCHANT_ID = env("ZARINPAL_MERCHANT_ID", "")
ZARINPAL_SANDBOX = env_bool("ZARINPAL_SANDBOX", True)
MAP_PROVIDER = env("MAP_PROVIDER", "none")  # none | neshan
NESHAN_API_KEY = env("NESHAN_API_KEY", "")
# Optional paid VIN decoder (see apps/vehicles/vin.py). Secrets stay in the environment, never in the database.
VINCARIO_API_KEY = env("VINCARIO_API_KEY", "")
VINCARIO_SECRET_KEY = env("VINCARIO_SECRET_KEY", "")
EMAIL_BACKEND = env("EMAIL_BACKEND", "common.mail.RuntimeEmailBackend")  # SMTP settings editable in the admin panel
EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "no-reply@cars.local")
FRONTEND_URL = env("FRONTEND_URL", "http://localhost:3000")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {"format": "%(asctime)s %(levelname)s [%(name)s] %(message)s"},
    },
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "standard"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
    "loggers": {
        "django.db.backends": {"level": "WARNING"},
        "cars": {"level": env("LOG_LEVEL", "INFO"), "handlers": ["console"], "propagate": False},
    },
}
