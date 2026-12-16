"""Test settings."""

import os
import tempfile
from pathlib import Path

os.environ.setdefault("OTEL_SDK_DISABLED", "true")
os.environ.setdefault("LOG_FORMAT", "json")

from .base import *  # noqa: F403, E402

DEBUG = True
SENTRY_DSN = ""
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

MEDIA_ROOT = Path(tempfile.mkdtemp(prefix="supermart-test-media-"))

REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    # Burst/POS throttles are for production capacity, not unit tests.
    "DEFAULT_THROTTLE_CLASSES": [],
}

INSTALLED_APPS = list(INSTALLED_APPS) + [  # noqa: F405
    "shared.testapp.apps.SharedTestappConfig",
]
TENANT_APPS = list(TENANT_APPS) + [  # noqa: F405
    "shared.testapp.apps.SharedTestappConfig",
]

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "supermart-test-cache",
    }
}

CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer",
    }
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
}
