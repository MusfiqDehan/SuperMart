"""Production settings."""

import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403

DEBUG = False

# Production must declare its real domains; the dev-friendly base default
# (localhost/.localhost) is rejected here so Host-header poisoning cannot slip
# through a forgotten env var.
_prod_hosts = [
    h.strip()
    for h in os.environ.get("ALLOWED_HOSTS", "").split(",")
    if h.strip()
]
_dev_only = {"localhost", "127.0.0.1", "0.0.0.0", ".localhost"}
if not _prod_hosts or set(_prod_hosts) <= _dev_only:
    raise ImproperlyConfigured(
        "ALLOWED_HOSTS must list the production domain(s); refusing to run with "
        "development defaults."
    )
ALLOWED_HOSTS = _prod_hosts  # noqa: F405

SECURE_SSL_REDIRECT = os.environ.get("SECURE_SSL_REDIRECT", "true").lower() in (
    "true",
    "1",
)
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_SECURE = True

# HSTS: force HTTPS for subsequent visits, including subdomains. Preload is
# opt-in until every subdomain is confirmed HTTPS-only.
SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", 31536000))
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = os.environ.get("SECURE_HSTS_PRELOAD", "false").lower() in (
    "true",
    "1",
)
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"

# Gate OpenAPI schema & Swagger UI in production to platform superadmins only.
SPECTACULAR_SETTINGS["SERVE_PERMISSIONS"] = [  # noqa: F405
    "apps.platform_owner.permissions.IsPlatformSuperAdmin",
]

# Reject dangerous CORS wildcard + credentials combination in production.
if CORS_ALLOW_ALL_ORIGINS and CORS_ALLOW_CREDENTIALS:  # noqa: F405
    raise ImproperlyConfigured(
        "CORS_ALLOW_ALL_ORIGINS cannot be enabled alongside CORS_ALLOW_CREDENTIALS in production."
    )
