"""Django settings for the Cosmara backend.

Values come from environment variables. In development they are read from a ``.env`` file in the
project root (see ``.env.example``). Real environment variables always take precedence over the file.

Sections follow the order in the Django settings reference:
paths, environment, core, applications, middleware, templates, database, authentication,
internationalisation, static files, then the project's own settings.
"""

import os
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

# --------------------------------------------------------------------------------------------------
# Paths and environment
# --------------------------------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def env(name, default=None, cast=str):
    """Read an optional environment variable and convert it to ``cast``."""
    value = os.environ.get(name)
    if value is None or value == "":
        if not isinstance(default, str) or default == "":
            return default
        value = default  # string defaults go through the same cast as real values
    if cast is bool:
        return value.strip().lower() in {"1", "true", "yes", "on"}
    if cast is list:
        return [item.strip() for item in value.split(",") if item.strip()]
    return cast(value)


def env_required(name):
    """Read an environment variable that must be set. Fails at startup if it is missing."""
    value = os.environ.get(name)
    if not value:
        raise ImproperlyConfigured(f"The environment variable {name} is not set. Add it to .env.")
    return value


# --------------------------------------------------------------------------------------------------
# Core
# --------------------------------------------------------------------------------------------------

SECRET_KEY = env_required("DJANGO_SECRET_KEY")
DEBUG = env("DJANGO_DEBUG", False, bool)
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver", list)

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# --------------------------------------------------------------------------------------------------
# Applications
# --------------------------------------------------------------------------------------------------

DJANGO_APPS = [
    "apps.core.admin_config.CosmaraAdminConfig",  # replaces django.contrib.admin (role-based admin site)
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "drf_spectacular",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
]

# Project apps live in ``apps/<name>``. The ``apps.`` prefix is added here, once.
LOCAL_APP_NAMES = [
    "core",
    "accounts",
    "cars",
    "reviews",
    "bookings",
    "payments",
    "airport",
    "weddings",
    "tours",
    "shop",
    "partners",
    "gallery",
    "support",
    "notifications",
    "storage",
]
LOCAL_APPS = [f"apps.{name}" for name in LOCAL_APP_NAMES]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

# --------------------------------------------------------------------------------------------------
# Middleware and templates
# --------------------------------------------------------------------------------------------------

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

# --------------------------------------------------------------------------------------------------
# Database (PostgreSQL). Django creates its own ``test_<DB_NAME>`` database for the test run.
# --------------------------------------------------------------------------------------------------

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env_required("DB_NAME"),
        "USER": env_required("DB_USER"),
        "PASSWORD": env_required("DB_PASSWORD"),
        "HOST": env_required("DB_HOST"),
        "PORT": env_required("DB_PORT"),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --------------------------------------------------------------------------------------------------
# Authentication
# --------------------------------------------------------------------------------------------------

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

# Cookies used by the API (set by the login endpoints, read by CookieJWTAuthentication).
AUTH_COOKIE_DOMAIN = env("COOKIE_DOMAIN", None)
AUTH_COOKIE_SECURE = not DEBUG
ACCESS_COOKIE = "cosmara_access"
REFRESH_COOKIE = "cosmara_refresh"
CSRF_COOKIE = "cosmara_csrf"

# --------------------------------------------------------------------------------------------------
# Internationalisation
# --------------------------------------------------------------------------------------------------

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Nairobi"
USE_I18N = True
USE_TZ = True

# --------------------------------------------------------------------------------------------------
# Static files
# --------------------------------------------------------------------------------------------------

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# --------------------------------------------------------------------------------------------------
# Django REST framework and JWT
# --------------------------------------------------------------------------------------------------

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "apps.core.schema.CsrfAwareAutoSchema",
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.core.authentication.CookieJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    # Lists return bare arrays by default, matching the frontend contract.
    # Views that need paging set pagination_class = StandardPagination explicitly.
    "DEFAULT_PAGINATION_CLASS": None,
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

SPECTACULAR_SETTINGS = {
    "TITLE": "Cosmara API",
    "DESCRIPTION": "Backend for the Cosmara car-hire platform. Sign in with POST /api/v1/auth/login/, "
                   "then use the Authorize button or the browser session cookies.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SERVE_PERMISSIONS": (["rest_framework.permissions.AllowAny"] if env("API_DOCS_PUBLIC", False, bool)
                          else ["apps.core.permissions.IsSuperAdmin"]),
    "COMPONENT_SPLIT_REQUEST": True,
    "SWAGGER_UI_SETTINGS": {"persistAuthorization": True, "tryItOutEnabled": True},
}

# --------------------------------------------------------------------------------------------------
# CORS and CSRF (the Next.js frontend calls the API with cookies)
# --------------------------------------------------------------------------------------------------

CORS_ALLOWED_ORIGINS = env("CORS_ALLOWED_ORIGINS", "http://localhost:3000", list)
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = CORS_ALLOWED_ORIGINS

# --------------------------------------------------------------------------------------------------
# HTTPS (only when not in debug mode)
# --------------------------------------------------------------------------------------------------

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env("DJANGO_SECURE_SSL_REDIRECT", True, bool)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    # Only enable once every subdomain of the domain is served over HTTPS.
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env("DJANGO_HSTS_INCLUDE_SUBDOMAINS", False, bool)
    SECURE_HSTS_PRELOAD = env("DJANGO_HSTS_PRELOAD", False, bool)

# --------------------------------------------------------------------------------------------------
# Product settings (Cosmara)
# --------------------------------------------------------------------------------------------------

FRONTEND_URL = env("FRONTEND_URL", "http://localhost:3000")
API_PUBLIC_URL = env("API_PUBLIC_URL", "http://localhost:8000")
TURNSTILE_SECRET_KEY = env("TURNSTILE_SECRET_KEY", "")
TEAM_INBOX = env("TEAM_INBOX", "cosmaragroup@gmail.com")
GOOGLE_CLIENT_ID = env("GOOGLE_CLIENT_ID", "")

PAYSTACK_SECRET_KEY = env("PAYSTACK_SECRET_KEY", "")

RESEND_API_KEY = env("RESEND_API_KEY", "")
RESEND_FROM_EMAIL = env("RESEND_FROM_EMAIL", "Cosmara <bookings@cosmara.co.ke>")

PAYMENT_WINDOW_MINUTES = 30          # bookings still unpaid after this expire (matches the old pg_cron job)
AIRPORT_CLOSE_AFTER_DAYS = 1         # pickups one day past arrival are closed (matches the old pg_cron job)
MAX_PAYMENT_ATTEMPTS = 3
MIN_PARTNER_AGE_YEARS = 18
MIN_CAR_PHOTOS = 5

# --------------------------------------------------------------------------------------------------
# Storage. "memory" for tests and local development, "r2" in production (Cloudflare R2).
# --------------------------------------------------------------------------------------------------

STORAGE_BACKEND = env("STORAGE_BACKEND", "memory")
R2 = {
    "ACCOUNT_ID": env("R2_ACCOUNT_ID", ""),
    "ACCESS_KEY_ID": env("R2_ACCESS_KEY_ID", ""),
    "SECRET_ACCESS_KEY": env("R2_SECRET_ACCESS_KEY", ""),
    "BUCKET": env("R2_BUCKET", "cosmara-media"),
    "PUBLIC_BASE_URL": env("R2_PUBLIC_BASE_URL", "https://images.cosmara.co.ke"),
}

# --------------------------------------------------------------------------------------------------
# Logging and error monitoring
# --------------------------------------------------------------------------------------------------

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
