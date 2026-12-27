"""Django settings. Everything secret or environment-specific comes from the environment."""

import os
from datetime import timedelta
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=None, cast=str):
    value = os.environ.get(name, default)
    if value is None or value == "":
        return default
    if cast is bool:
        return str(value).lower() in {"1", "true", "yes", "on"}
    if cast is list:
        return [item.strip() for item in str(value).split(",") if item.strip()]
    return cast(value)


SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = env("DJANGO_DEBUG", False, bool)
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver", list)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.postgres",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "apps.core",
    "apps.accounts",
    "apps.cars",
    "apps.reviews",
    "apps.bookings",
    "apps.payments",
    "apps.airport",
    "apps.weddings",
    "apps.tours",
    "apps.shop",
    "apps.partners",
    "apps.gallery",
    "apps.support",
    "apps.notifications",
    "apps.storage",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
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

DATABASES = {
    "default": dj_database_url.config(
        default="postgres://postgres:postgres@localhost:5432/cosmara_dev",
        conn_max_age=60,
    )
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# New passwords use PBKDF2. Imported Supabase bcrypt hashes are still verified, then upgraded on login.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "apps.accounts.hashers.SupabaseBcryptHasher",
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Nairobi"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---- API -------------------------------------------------------------------

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "apps.core.schema.CsrfAwareAutoSchema",
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.core.authentication.CookieJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "apps.core.exceptions.exception_handler",
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "120/min",
        "user": "600/min",
        "auth": "10/min",
        "public_write": "20/min",
        "webhook": "300/min",
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=30),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": SECRET_KEY,
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

AUTH_COOKIE_DOMAIN = env("COOKIE_DOMAIN", None)
AUTH_COOKIE_SECURE = not DEBUG
ACCESS_COOKIE = "cosmara_access"
REFRESH_COOKIE = "cosmara_refresh"
CSRF_COOKIE = "cosmara_csrf"

CORS_ALLOWED_ORIGINS = env("CORS_ALLOWED_ORIGINS", "http://localhost:3000", list)
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = CORS_ALLOWED_ORIGINS

# ---- Product settings --------------------------------------------------------

FRONTEND_URL = env("FRONTEND_URL", "http://localhost:3000")
API_PUBLIC_URL = env("API_PUBLIC_URL", "http://localhost:8000")
TURNSTILE_SECRET_KEY = env("TURNSTILE_SECRET_KEY", "")
TEAM_INBOX = env("TEAM_INBOX", "cosmaragroup@gmail.com")
RESEND_API_KEY = env("RESEND_API_KEY", "")
RESEND_FROM_EMAIL = env("RESEND_FROM_EMAIL", "Cosmara <bookings@cosmara.co.ke>")
GOOGLE_CLIENT_ID = env("GOOGLE_CLIENT_ID", "")

PAYMENT_WINDOW_MINUTES = 30          # bookings still unpaid after this expire (matches the old pg_cron job)
AIRPORT_CLOSE_AFTER_DAYS = 1         # pickups one day past arrival are closed (matches the old pg_cron job)
MAX_PAYMENT_ATTEMPTS = 3
MIN_PARTNER_AGE_YEARS = 18
MIN_CAR_PHOTOS = 5

PAYSTACK_SECRET_KEY = env("PAYSTACK_SECRET_KEY", "")

# ---- Storage -----------------------------------------------------------------

STORAGE_BACKEND = env("STORAGE_BACKEND", "memory")   # "r2" in production, "memory" in tests and local dev
R2 = {
    "ACCOUNT_ID": env("R2_ACCOUNT_ID", ""),
    "ACCESS_KEY_ID": env("R2_ACCESS_KEY_ID", ""),
    "SECRET_ACCESS_KEY": env("R2_SECRET_ACCESS_KEY", ""),
    "BUCKET": env("R2_BUCKET", "cosmara-media"),
    "PUBLIC_BASE_URL": env("R2_PUBLIC_BASE_URL", "https://images.cosmara.co.ke"),
}

# ---- Logging and monitoring ---------------------------------------------------

SENTRY_DSN = env("SENTRY_DSN", "")
if SENTRY_DSN:
    import sentry_sdk

    sentry_sdk.init(dsn=SENTRY_DSN, traces_sample_rate=0.1)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
}

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env("DJANGO_SECURE_SSL_REDIRECT", True, bool)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000

SPECTACULAR_SETTINGS = {
    "TITLE": "Cosmara API",
    "DESCRIPTION": "Backend for the Cosmara car-hire platform. Sign in with POST /api/v1/auth/login/, "
                   "then use the Authorize button or the browser session cookies.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SERVE_PERMISSIONS": (["rest_framework.permissions.AllowAny"] if env("API_DOCS_PUBLIC", default=False, cast=bool)
                          else ["apps.core.permissions.IsSuperAdmin"]),
    "COMPONENT_SPLIT_REQUEST": True,
    "SWAGGER_UI_SETTINGS": {"persistAuthorization": True, "tryItOutEnabled": True},
}
