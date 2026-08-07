"""
Base settings shared by all environments. Nothing environment-specific
(DEBUG, ALLOWED_HOSTS, security headers) lives here — see dev.py / prod.py.
"""
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # Third-party
    "rest_framework",
    "rest_framework.authtoken",
    "django_filters",
    "drf_spectacular",
    "widget_tweaks",
    "django_celery_results",
    # Local apps
    "common",
    "accounts",
    "projects",
    "surveys",
    "uploads",
    "processing",
    "viewers",
    "measurements",
    "audit",
    "api",
]

MIDDLEWARE = [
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
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "common.context_processors.site_settings",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": env.db("DATABASE_URL"),
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "projects:dashboard"
LOGOUT_REDIRECT_URL = "accounts:login"

# Session-backed rather than the default cookie-first FallbackStorage: a
# message set right before a redirect (e.g. a failed login) otherwise races
# other near-simultaneous requests (favicon, CDN assets) over whose
# Set-Cookie "wins", which can make the message flash and then disappear.
# Session storage is keyed by the stable sessionid cookie, so it isn't racy.
MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

PRIVATE_MEDIA_ROOT = env("PRIVATE_MEDIA_ROOT", default=str(BASE_DIR / "private_media"))
PRIVATE_MEDIA_ROOT = Path(PRIVATE_MEDIA_ROOT)
PRIVATE_MEDIA_URL_PREFIX = "files" 

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://127.0.0.1:6379/0")
CELERY_RESULT_BACKEND = "django-db"
CELERY_CACHE_BACKEND = "django-cache"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TASK_TRACK_STARTED = True
CELERY_TIMEZONE = TIME_ZONE
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env("REDIS_CACHE_URL", default="redis://127.0.0.1:6379/1"),
    }
}

RATE_LIMIT_LOGIN_PER_MIN = env.int("RATE_LIMIT_LOGIN_PER_MIN", default=5)
RATE_LIMIT_PASSWORD_RESET_PER_MIN = env.int("RATE_LIMIT_PASSWORD_RESET_PER_MIN", default=5)
RATE_LIMIT_UPLOAD_PER_MIN = env.int("RATE_LIMIT_UPLOAD_PER_MIN", default=10)
RATE_LIMIT_ARCHIVE_UPLOAD_PER_MIN = env.int("RATE_LIMIT_ARCHIVE_UPLOAD_PER_MIN", default=3)
RATE_LIMIT_PROCESSING_RETRY_PER_MIN = env.int("RATE_LIMIT_PROCESSING_RETRY_PER_MIN", default=5)
RATE_LIMIT_API_GENERAL_PER_MIN = env.int("RATE_LIMIT_API_GENERAL_PER_MIN", default=100)

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework.authentication.TokenAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "common.pagination.StandardResultsPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.AnonRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "user": f"{RATE_LIMIT_API_GENERAL_PER_MIN}/min",
        "anon": f"{RATE_LIMIT_API_GENERAL_PER_MIN}/min",
        "auth": f"{RATE_LIMIT_LOGIN_PER_MIN}/min",
        "processing_retry": f"{RATE_LIMIT_PROCESSING_RETRY_PER_MIN}/min",
    },
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Drone Mapping Platform API",
    "DESCRIPTION": "API for managing construction drone survey projects, uploads, processing and measurements.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

MAX_UPLOAD_FILE_SIZE_MB = env.int("MAX_UPLOAD_FILE_SIZE_MB", default=500)

ALLOWED_UPLOAD_EXTENSIONS = [".tif", ".tiff", ".glb", ".json"]

DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

# Archive (.zip) upload: photogrammetry tool output folders routinely run to
# thousands of files (raw photos, reports, logs) alongside a handful of real
# deliverables -- see uploads.archive. Limits guard against zip bombs (a
# small compressed file expanding to an absurd size/entry count) rather than
# reflecting genuine expected archive sizes, which can be large.
MAX_ARCHIVE_UPLOAD_SIZE_MB = env.int("MAX_ARCHIVE_UPLOAD_SIZE_MB", default=10_000)
MAX_ARCHIVE_UNCOMPRESSED_MB = env.int("MAX_ARCHIVE_UNCOMPRESSED_MB", default=50_000)
MAX_ARCHIVE_ENTRIES = env.int("MAX_ARCHIVE_ENTRIES", default=50_000)

MAX_IMAGE_PIXELS = env.int("MAX_IMAGE_PIXELS", default=6_000_000_000)

PROCESSING_ENGINE = env("PROCESSING_ENGINE", default="processing.engines.StubEngine")

MAX_PROCESSING_RETRIES = env.int("MAX_PROCESSING_RETRIES", default=3)
