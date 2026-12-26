"""Django settings. Everything that differs between environments comes from the environment.

Deliberately absent: django.contrib.* (accounts and sessions are our own tables) and SECRET_KEY
(nothing here uses Django's signing, and any use without a key fails loudly).
"""
from config import env

DEBUG = False
# nginx is the only client and nothing uses the Host header. Writes are checked by Origin.
ALLOWED_HOSTS = ["*"]
ALLOWED_ORIGINS = env.items("ALLOWED_ORIGINS", "https://localhost")
# Behind nginx: take the client's address from X-Forwarded-For.
TRUST_PROXY = env.boolean("TRUST_PROXY", True)
RATE_LIMIT_MAX = env.integer("RATE_LIMIT_MAX", 100)
AUTH_RATE_LIMIT_MAX = env.integer("AUTH_RATE_LIMIT_MAX", 10)

# Signs the session cookie. Changing it logs out everyone who logged in on Django.
JWT_SECRET = env.secret("JWT_SECRET")
COOKIE_SECURE = env.boolean("COOKIE_SECURE", True)
SESSION_TTL_SECONDS = env.integer("SESSION_TTL_DAYS", 30) * 24 * 60 * 60
START_RATING = env.integer("START_RATING", 1200, minimum=0)

DATABASES = {"default": env.database(env.text("DATABASE_URL"))}

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
INSTALLED_APPS = ["rest_framework", "core", "accounts", "problems", "races", "progression"]
MIDDLEWARE = [
    "core.middleware.RequestLogMiddleware",
    "django.middleware.common.CommonMiddleware",  # only for Content-Length
    "core.middleware.OriginMiddleware",
]
APPEND_SLASH = False
# core.body enforces the real limit (16 KB) with the right status code.
DATA_UPLOAD_MAX_MEMORY_SIZE = None

USE_TZ = True
TIME_ZONE = "UTC"
USE_I18N = False

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["core.rendering.Json"],
    "DEFAULT_CONTENT_NEGOTIATION_CLASS": "core.rendering.AlwaysJson",
    "DEFAULT_PARSER_CLASSES": [],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "core.errors.exception_handler",
}

# Celery's own queue. Database 1 keeps it apart from the judge's queues in database 0.
CELERY_BROKER_URL = env.text("CELERY_BROKER_URL", "redis://localhost:6379/1")

LOG_LEVEL = env.text("LOG_LEVEL", "info").upper()
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"pino": {"()": "core.logs.PinoFormatter"}},
    "handlers": {"stdout": {"class": "logging.StreamHandler", "stream": "ext://sys.stdout", "formatter": "pino"}},
    "root": {"handlers": ["stdout"], "level": LOG_LEVEL},
    "loggers": {
        "django": {"handlers": [], "propagate": True, "level": "WARNING"},
        # Unhandled exceptions only: refused requests (4xx) are already in the request log.
        "django.request": {"level": "ERROR"},
    },
}
