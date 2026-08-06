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

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

# Public MEDIA is intentionally unused for survey assets — everything survey-related
# (raw uploads, previews, orthomosaics, GLB models) is private and only ever served
# through the authenticated, permission-checked view in common.views.serve_protected_file.
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

PRIVATE_MEDIA_ROOT = env("PRIVATE_MEDIA_ROOT", default=str(BASE_DIR / "private_media"))
PRIVATE_MEDIA_ROOT = Path(PRIVATE_MEDIA_ROOT)
PRIVATE_MEDIA_URL_PREFIX = "files"  # -> /files/<token>/...

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Celery
# ---------------------------------------------------------------------------
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://127.0.0.1:6379/0")
CELERY_RESULT_BACKEND = "django-db"
CELERY_CACHE_BACKEND = "django-cache"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TASK_TRACK_STARTED = True
CELERY_TIMEZONE = TIME_ZONE
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True

# ---------------------------------------------------------------------------
# Cache — backs rate limiting (common.ratelimit + DRF throttles below).
# Redis-based rather than the default in-process LocMemCache so limits are
# correctly shared across multiple worker processes, not just per-process.
# Separate DB index from Celery's broker (db 0) to keep keyspaces apart.
# ---------------------------------------------------------------------------
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env("REDIS_CACHE_URL", default="redis://127.0.0.1:6379/1"),
    }
}

# ---------------------------------------------------------------------------
# Rate limiting — configurable via env so ops can tune without a code change.
# Applied both to plain Django views (common.ratelimit.rate_limit) and DRF
# endpoints (DEFAULT_THROTTLE_RATES below) since this project's upload/retry
# endpoints are template views, not DRF viewsets.
# ---------------------------------------------------------------------------
RATE_LIMIT_LOGIN_PER_MIN = env.int("RATE_LIMIT_LOGIN_PER_MIN", default=5)
RATE_LIMIT_UPLOAD_PER_MIN = env.int("RATE_LIMIT_UPLOAD_PER_MIN", default=10)
RATE_LIMIT_PROCESSING_RETRY_PER_MIN = env.int("RATE_LIMIT_PROCESSING_RETRY_PER_MIN", default=5)
RATE_LIMIT_API_GENERAL_PER_MIN = env.int("RATE_LIMIT_API_GENERAL_PER_MIN", default=100)

# ---------------------------------------------------------------------------
# Django REST Framework / drf-spectacular
# ---------------------------------------------------------------------------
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

# ---------------------------------------------------------------------------
# Upload limits / validation
# ---------------------------------------------------------------------------
MAX_UPLOAD_FILE_SIZE_MB = env.int("MAX_UPLOAD_FILE_SIZE_MB", default=500)
# Only pre-processed deliverables are accepted — a georeferenced orthomosaic
# (.tif/.tiff) and/or a 3D model (.glb, the self-contained glTF binary
# format — plain .gltf is JSON referencing external .bin/texture files, which
# doesn't fit a single-file upload). Raw drone photos are not uploaded at
# all; see uploads/services.py and processing/services.py.
ALLOWED_UPLOAD_EXTENSIONS = [".tif", ".tiff", ".glb"]

DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024  # 10MB — files stream to disk beyond this
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

# Pillow refuses to open images above this pixel count as a decompression-
# bomb guard (default ~179 megapixels — far too small for a real orthomosaic,
# which can legitimately be several gigapixels for a large site). Applied to
# PIL.Image.MAX_IMAGE_PIXELS in common.apps.CommonConfig.ready(). Sized with
# headroom over what a compressed file up to MAX_UPLOAD_FILE_SIZE_MB could
# plausibly decompress to — not disabled outright, since that would remove
# the decompression-bomb protection entirely rather than just right-size it.
MAX_IMAGE_PIXELS = env.int("MAX_IMAGE_PIXELS", default=6_000_000_000)

# Separate, much tighter cap: MAX_IMAGE_PIXELS above only guards against
# obviously-fake/malicious images (a tiny file claiming absurd dimensions);
# it does not mean fully decoding an image that size into RAM is safe on
# this machine. Pillow has no streaming/tiled decoder for arbitrary TIFF
# compression, so rendering a GeoTIFF to a web image needs the whole thing
# in memory at once (~4 bytes/pixel once converted to RGBA). A file at the
# old, more permissive limit was observed to crash a worker with
# MemoryError. Tune this to your machine's available RAM if you hit it
# with a legitimately large file — it's deliberately conservative by
# default rather than crash-and-retry-forever.
MAX_SAFE_DECODE_PIXELS = env.int("MAX_SAFE_DECODE_PIXELS", default=500_000_000)

# ---------------------------------------------------------------------------
# Processing pipeline
# ---------------------------------------------------------------------------
# Swap for a real photogrammetry engine (e.g. one wrapping OpenDroneMap) by
# pointing this at a class implementing processing.engines.ProcessingEngine.
PROCESSING_ENGINE = env("PROCESSING_ENGINE", default="processing.engines.StubEngine")

# How many times a FAILED job may be re-triggered before start_processing
# refuses further attempts (a fresh upload resets the count to 0 — this
# caps retrying the *same* failure blindly, not overall processing runs).
MAX_PROCESSING_RETRIES = env.int("MAX_PROCESSING_RETRIES", default=3)
