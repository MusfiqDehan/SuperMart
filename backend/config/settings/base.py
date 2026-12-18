"""Shared Django settings for SuperMart Backend."""

from __future__ import annotations

import os
import socket
from datetime import timedelta
from pathlib import Path

import dj_database_url
from corsheaders.defaults import default_headers as cors_default_headers

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def is_running_in_docker() -> bool:
    return Path("/.dockerenv").exists()


def first_resolvable_host(host_candidates: list[str | None]) -> str | None:
    for host in host_candidates:
        if not host:
            continue
        try:
            socket.getaddrinfo(host, None)
            return host
        except OSError:
            continue
    return None


SECRET_KEY = os.environ.get("SECRET_KEY", "").strip()
if not SECRET_KEY:
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured(
        "SECRET_KEY environment variable is required. "
        "Copy it from .env.example and generate a strong value for production."
    )

DEBUG = os.environ.get("DEBUG", "false").lower() in ("true", "1")

ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get(
        # Dot-prefixed .localhost keeps tenant subdomains working in dev/test;
        # production MUST override this via the environment.
        "ALLOWED_HOSTS",
        "localhost,127.0.0.1,.localhost",
    ).split(",")
    if h.strip()
]

SHARED_APPS = [
    "django_tenants",
    "apps.tenancy.apps.TenancyConfig",
    "apps.platform_owner.apps.PlatformOwnerConfig",
    "apps.billing.apps.BillingConfig",
    "apps.integrations.apps.IntegrationsConfig",
    "apps.notifications.apps.NotificationsConfig",
    "shared.apps.SharedConfig",
    "channels",
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.admin",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "drf_spectacular",
]

TENANT_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "shared.apps.SharedConfig",
    "rest_framework_simplejwt.token_blacklist",
    "apps.tenancy.apps.TenancyConfig",
    "apps.access.apps.AccessConfig",
    "apps.branch.apps.BranchConfig",
    "apps.inventory.apps.InventoryConfig",
    "apps.configuration.apps.ConfigurationConfig",
    "apps.billing.apps.BillingConfig",
    "apps.integrations.apps.IntegrationsConfig",
    "apps.hrm.apps.HrmConfig",
    "apps.ecommerce.apps.EcommerceConfig",
    "apps.notifications.apps.NotificationsConfig",
]

INSTALLED_APPS = list(SHARED_APPS) + [
    app for app in TENANT_APPS if app not in SHARED_APPS
]

TENANT_MODEL = "tenancy.Tenant"
TENANT_DOMAIN_MODEL = "tenancy.Domain"
PUBLIC_SCHEMA_URLCONF = "config.public_urls"
DATABASE_ROUTERS = ["django_tenants.routers.TenantSyncRouter"]
# When a Host header matches no Domain row, django-tenants serves the public schema.
# This deployment depends on that: there is no Domain row for the public host, so
# turning it off would 404 the entire public API (registration, login, docs). It is
# env-configurable for deployments that do register a public domain.
#
# The dangerous half of the fallback -- a request that explicitly names a tenant
# quietly landing on the public schema, where every feature-gated endpoint 403s while
# others still return 200 -- is caught in MobileAwareTenantMainMiddleware instead.
SHOW_PUBLIC_IF_NO_TENANT_FOUND = os.environ.get(
    "SHOW_PUBLIC_IF_NO_TENANT_FOUND", "true"
).lower() in ("true", "1")

MIDDLEWARE = [
    "apps.tenancy.middleware.MobileAwareTenantMainMiddleware",
    "apps.tenancy.middleware.TenantReadOnlyMiddleware",
    "shared.middleware.request_context.RequestContextMiddleware",
    "shared.middleware.timezone.TimezoneMiddleware",
    "shared.middleware.timing.TimingMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# Wildcard CORS with credentials is never safe: default to explicit origins and
# require CORS_ALLOWED_ORIGINS in every environment. Dev fallbacks kick in only
# when DEBUG is on.
_cors_allow_all = os.environ.get("CORS_ALLOW_ALL_ORIGINS", "false").lower() in (
    "true",
    "1",
)
CORS_ALLOW_ALL_ORIGINS = _cors_allow_all
if not _cors_allow_all:
    CORS_ALLOWED_ORIGINS = [
        o.strip()
        for o in os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",")
        if o.strip()
    ]
    if DEBUG and not CORS_ALLOWED_ORIGINS:
        CORS_ALLOWED_ORIGINS = [
            "http://localhost:3000",
            "http://localhost:3002",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:3002",
        ]

CORS_ALLOW_CREDENTIALS = os.environ.get("CORS_ALLOW_CREDENTIALS", "true").lower() in (
    "true",
    "1",
)
CORS_ALLOW_HEADERS = list(cors_default_headers) + [
    "x-tenant-subdomain",
    "x-tenant-schema",
    "x-store-cart",
]

_cors_allowed_origin_regexes = [
    o.strip()
    for o in os.environ.get("CORS_ALLOWED_ORIGIN_REGEXES", "").split(",")
    if o.strip()
]

# Tauri desktop WebView origins (Linux/macOS/Windows) — not covered by tenant subdomain regex.
TAURI_DESKTOP_CORS_ORIGIN_REGEXES = [
    r"^tauri://localhost$",
    r"^https?://tauri\.localhost$",
]

TENANT_ROOT_DOMAIN = (
    os.environ.get("TENANT_ROOT_DOMAIN", "supermart.musfiqdehan.com").strip().lower()
)

if _cors_allowed_origin_regexes:
    CORS_ALLOWED_ORIGIN_REGEXES = (
        _cors_allowed_origin_regexes + TAURI_DESKTOP_CORS_ORIGIN_REGEXES
    )
elif not DEBUG:
    root_domain = TENANT_ROOT_DOMAIN.replace(".", r"\.")
    CORS_ALLOWED_ORIGIN_REGEXES = [
        rf"^https://([a-z0-9-]+\.)?{root_domain}$",
        *TAURI_DESKTOP_CORS_ORIGIN_REGEXES,
    ]

CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",")
    if o.strip()
]

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True
CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_SECURE = not DEBUG
SECURE_SSL_REDIRECT = os.environ.get("SECURE_SSL_REDIRECT", "false").lower() in (
    "true",
    "1",
)

PUBLIC_DOMAIN = os.environ.get("PUBLIC_DOMAIN", "").strip().lower()
TENANT_BASE_DOMAIN = os.environ.get("TENANT_BASE_DOMAIN", "").strip().lower()
TENANT_POST_LOGIN_PATH = (
    os.environ.get("TENANT_POST_LOGIN_PATH", "/dashboard").strip() or "/dashboard"
)
FRONTEND_BASE_URL = os.environ.get("FRONTEND_BASE_URL", "").strip()
PUBLIC_FRONTEND_URL = os.environ.get("PUBLIC_FRONTEND_URL", FRONTEND_BASE_URL).strip()
TENANT_FRONTEND_BASE_DOMAIN = (
    os.environ.get("TENANT_FRONTEND_BASE_DOMAIN", TENANT_BASE_DOMAIN).strip().lower()
)
TENANT_FRONTEND_SCHEME = os.environ.get(
    "TENANT_FRONTEND_SCHEME", "http" if DEBUG else "https"
).strip().lower() or ("http" if DEBUG else "https")
TENANT_FRONTEND_PORT = os.environ.get("TENANT_FRONTEND_PORT", "").strip()
SEED_DEMO_TENANT = os.environ.get("SEED_DEMO_TENANT", "false").lower() in ("true", "1")
DEMO_TENANT_SUBDOMAIN = os.environ.get("DEMO_TENANT_SUBDOMAIN", "demo").strip() or "demo"
DEMO_TENANT_EMAIL = os.environ.get("DEMO_TENANT_EMAIL", "demo@localhost").strip()
DEMO_TENANT_PASSWORD = os.environ.get("DEMO_TENANT_PASSWORD", "DemoPass123!")
DEMO_TENANT_NAME = os.environ.get("DEMO_TENANT_NAME", "Demo Market").strip() or "Demo Market"
# Storefront customer identity for the demo tenant. Deliberately separate from
# DEMO_TENANT_EMAIL: the staff User login (tenancy/auth/login) and the storefront
# CustomerAccount login (ecommerce/storefront/auth/login) are disjoint auth
# systems, so one email cannot demo both flows. Defaults to the tenant password
# so there is only one secret to remember locally.
DEMO_CUSTOMER_EMAIL = os.environ.get("DEMO_CUSTOMER_EMAIL", "shopper@localhost").strip() or "shopper@localhost"
DEMO_CUSTOMER_PASSWORD = os.environ.get("DEMO_CUSTOMER_PASSWORD", "").strip() or DEMO_TENANT_PASSWORD
DEMO_CUSTOMER_NAME = os.environ.get("DEMO_CUSTOMER_NAME", "Demo Shopper").strip() or "Demo Shopper"
DEMO_CUSTOMER_PHONE = os.environ.get("DEMO_CUSTOMER_PHONE", "+8801712345678").strip()
# Storefront session/cart cookies. The storefront frontend and the API are
# different sites (dev: demo.localhost:3002 -> localhost:8002; prod:
# <tenant>.<domain> -> api.<domain>), so `SameSite=Lax` cookies are never sent
# back on the XHR/fetch that every storefront call uses. Browsers require
# `Secure` alongside `SameSite=None`; localhost and *.localhost qualify as
# trustworthy origins, so plain-HTTP local dev still stores the cookie.
# Override to "Lax" if the API is ever served over plain HTTP on a host that is
# not localhost — that reverts to first-party-only sessions.
STOREFRONT_COOKIE_SAMESITE = os.environ.get("STOREFRONT_COOKIE_SAMESITE", "None").strip() or "None"
STOREFRONT_COOKIE_SECURE = os.environ.get("STOREFRONT_COOKIE_SECURE", "true").lower() in ("true", "1")
TENANT_ONBOARDING_LINKS_PUBLIC = os.environ.get(
    "TENANT_ONBOARDING_LINKS_PUBLIC", "false"
).lower() in (
    "true",
    "1",
)
BACKEND_BASE_URL = (
    os.environ.get("BACKEND_BASE_URL", "http://localhost:8002").strip().rstrip("/")
)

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

try:
    DB_CONN_MAX_AGE = max(0, int(os.environ.get("DB_CONN_MAX_AGE", "0")))
except ValueError:
    DB_CONN_MAX_AGE = 0

if os.environ.get("USE_PGBOUNCER", "").strip().lower() in ("1", "true", "yes", "on"):
    DB_CONN_MAX_AGE = 0

_database_url = os.environ.get("DATABASE_URL", "")
if _database_url:
    _db_cfg = dj_database_url.parse(
        _database_url,
        conn_max_age=DB_CONN_MAX_AGE,
        conn_health_checks=os.environ.get("USE_PGBOUNCER", "").strip().lower()
        not in ("1", "true", "yes", "on"),
    )
    db_host = _db_cfg.get("HOST")
    if not is_running_in_docker() and db_host in {
        "db",
        "postgres",
        "postgresql",
        "supermart-db-local",
    }:
        _db_cfg["HOST"] = os.environ.get("LOCAL_DB_HOST", "localhost")
        if not os.environ.get("LOCAL_DB_PORT") and str(_db_cfg.get("PORT") or "") in {
            "",
            "5432",
        }:
            _db_cfg["PORT"] = "5452"
        else:
            _db_cfg["PORT"] = (
                os.environ.get("LOCAL_DB_PORT") or _db_cfg.get("PORT") or 5432
            )
    if is_running_in_docker():
        resolved_host = first_resolvable_host(
            [
                _db_cfg.get("HOST"),
                os.environ.get("DOCKER_DB_HOST", ""),
                os.environ.get("POSTGRES_HOST", ""),
                "supermart-db-local",
                "db",
                "postgres",
            ]
        )
        if resolved_host:
            _db_cfg["HOST"] = resolved_host
    _db_cfg["ENGINE"] = "django_tenants.postgresql_backend"
    if os.environ.get("USE_PGBOUNCER", "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    ):
        # Required for PgBouncer transaction pooling with Django.
        _db_cfg["DISABLE_SERVER_SIDE_CURSORS"] = True
    DATABASES = {"default": _db_cfg}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django_tenants.postgresql_backend",
            "NAME": os.environ.get("DB_NAME", "supermart_db"),
            "USER": os.environ.get("DB_USER", "postgres"),
            "PASSWORD": os.environ.get("DB_PASSWORD", "postgres"),
            "HOST": os.environ.get("DB_HOST", "localhost"),
            "PORT": os.environ.get("DB_PORT", "5432"),
            "CONN_MAX_AGE": DB_CONN_MAX_AGE,
            "CONN_HEALTH_CHECKS": True,
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Dhaka"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"] if (BASE_DIR / "static").exists() else []
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
DEFAULT_FILE_STORAGE = "django.core.files.storage.FileSystemStorage"

CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://redis:6379/0")
CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND", "redis://redis:6379/1")
CELERY_TASK_TRACK_STARTED = True
CELERY_WORKER_SEND_TASK_EVENTS = True
CELERY_TASK_SEND_SENT_EVENT = True
CELERY_TASK_TIME_LIMIT = int(os.environ.get("CELERY_TASK_TIME_LIMIT", "300"))
CELERY_TASK_SOFT_TIME_LIMIT = int(os.environ.get("CELERY_TASK_SOFT_TIME_LIMIT", "240"))
CELERY_BEAT_SCHEDULE = {
    "process-email-queue": {
        "task": "apps.tenancy.tasks.process_email_queue_task",
        "schedule": timedelta(seconds=60),
    },
    "expire-storefront-orders": {
        "task": "apps.ecommerce.tasks.expire_pending_storefront_orders",
        "schedule": timedelta(minutes=5),
    },
    "dispatch-due-meta-scheduled-posts": {
        "task": "apps.integrations.tasks.dispatch_due_meta_scheduled_posts",
        "schedule": timedelta(seconds=60),
    },
}

_redis_cache_url = os.environ.get("REDIS_CACHE_URL", "").strip()
if _redis_cache_url:
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": _redis_cache_url,
            "OPTIONS": {"CLIENT_CLASS": "django_redis.client.DefaultClient"},
            "KEY_PREFIX": "supermart",
        }
    }
elif DEBUG:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "supermart-dev-cache",
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": "redis://redis:6379/2",
            "OPTIONS": {"CLIENT_CLASS": "django_redis.client.DefaultClient"},
            "KEY_PREFIX": "supermart",
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "tenancy.User"

# Number of trusted reverse proxies in front of the app, used for throttle client
# identification. 1 behind Traefik in production; 0 when hit directly (local dev).
_num_proxies_raw = os.environ.get("NUM_PROXIES", "").strip()
_num_proxies = int(_num_proxies_raw) if _num_proxies_raw.isdigit() else 0

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.access.authentication.CookieAwareJWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.ScopedRateThrottle",
        "shared.api.throttling.BurstUserRateThrottle",
        "shared.api.throttling.BurstAnonRateThrottle",
        "shared.api.throttling.SustainedAnonRateThrottle",
    ],
    # Without this, DRF idents throttled clients by the whole X-Forwarded-For chain,
    # which the client controls -- a spoofed header mints a fresh bucket per request
    # and defeats the login rate limit below. Set to the number of trusted proxies in
    # front of the app (Traefik = 1) so DRF reads the hop the proxy appended.
    "NUM_PROXIES": _num_proxies,
    "DEFAULT_THROTTLE_RATES": {
        "tenant_registration": "10/hour",
        "tenant_auth": "30/minute",
        "tenant_password_reset": "10/hour",
        "tenant_password_setup": "20/hour",
        "tenant_employee_invitation": "60/hour",
        "superadmin_invitation": "60/hour",
        "platform_auth": "30/minute",
        "platform_password_reset": "10/hour",
        "platform_password_setup": "20/hour",
        "burst_user": "120/minute",
        "pos_checkout": "60/minute",
        "burst_anon": "30/minute",
        "sustained_anon": "300/hour",
        "tenant_auth_refresh": "30/minute",
        "platform_auth_refresh": "30/minute",
        "storefront_public": "60/minute",
        "storefront_cart": "60/minute",
        "storefront_checkout": "20/minute",
        "storefront_auth": "20/minute",
        "integrations_oauth": "30/minute",
        "integrations_webhook": "120/minute",
        "integrations_test": "20/minute",
    },
    "EXCEPTION_HANDLER": "shared.responses.handler.custom_exception_handler",
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
    ],
    "DEFAULT_PAGINATION_CLASS": "shared.pagination.CursorPagination",
    "PAGE_SIZE": 20,
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=2),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "SuperMart PoS API",
    "DESCRIPTION": "API documentation for the SuperMart Point of Sale SaaS platform",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SERVE_PERMISSIONS": (
        ["rest_framework.permissions.AllowAny"]
        if DEBUG
        else ["apps.platform_owner.permissions.IsPlatformSuperAdmin"]
    ),
    "SERVE_URLCONF": ["config.public_urls", "config.urls"],
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": r"/api/v1",
    "SECURITY": [{"bearerAuth": []}],
    "APPEND_COMPONENTS": {
        "securitySchemes": {
            "bearerAuth": {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "JWT",
            }
        }
    },
    "TAGS": [
        {
            "name": "Tenancy - Public",
            "description": "Unauthenticated public-schema tenant onboarding, auth, and password flows.",
        },
        {
            "name": "Tenancy - Tenant",
            "description": "Authenticated tenant-scoped user, branding, and settings operations.",
        },
        {
            "name": "Billing - Public",
            "description": "Unauthenticated payment gateway callbacks and subscription redirect handlers.",
        },
        {
            "name": "Billing - Tenant",
            "description": "Tenant administrator subscription, invoice, and gateway configuration operations.",
        },
        {
            "name": "Billing - Platform Admin",
            "description": "Platform administrator billing catalog, gateways, packages, and invoice management.",
        },
        {
            "name": "Access - Tenant",
            "description": "Tenant-scoped role-based access control for roles, permissions, and assignments.",
        },
        {
            "name": "Branch - Public",
            "description": "Unauthenticated read-only branch listings for tenant storefronts.",
        },
        {
            "name": "Branch - Tenant",
            "description": "Authenticated tenant branch management, summaries, and manager assignment.",
        },
        {
            "name": "Inventory - Tenant",
            "description": (
                "Authenticated tenant inventory catalog, stock, procurement, "
                "promotions, and dashboard operations."
            ),
        },
        {
            "name": "Inventory - Public",
            "description": (
                "Unauthenticated tenant-scoped product and package lookup for "
                "consumer QR code scans."
            ),
        },
        {
            "name": "POS - Tenant",
            "description": (
                "Authenticated tenant point-of-sale operations: enriched product "
                "catalog with search/scan/cart-lookup filters, branch-configurable "
                "payment methods, tenant-wide and per-branch POS configuration, "
                "POS customer directory with inline loyalty points, checkout, cart "
                "validation, and order search/filter management. All endpoints are "
                "strictly branch-scoped."
            ),
        },
        {
            "name": "Configuration - Tenant",
            "description": (
                "Authenticated tenant configuration for POS checkout receipts: "
                "field catalog with checkbox toggles, tenant-wide defaults with "
                "per-branch overrides, receipt JSON/PDF reprint, and policy text."
            ),
        },
        {
            "name": "Platform Owner",
            "description": (
                "Platform operator console APIs on the public schema. Invite-only team "
                "access — no self-registration. Authentication, invitations, user "
                "management, global settings, feature registry, and tenant administration."
            ),
        },
        {
            "name": "Integrations - Platform Admin",
            "description": "Platform-governed third-party plugin access, credentials, and health checks.",
        },
        {
            "name": "Integrations - Tenant",
            "description": "Tenant-scoped third-party plugin configuration, testing, and courier fulfillment.",
        },
        {
            "name": "Integrations - Public",
            "description": "Public OAuth callbacks, payment callbacks, and courier webhooks.",
        },
        {
            # The hrm views tag themselves with the bare app label rather than one of
            # the "Domain - Scope" names above, so this entry keeps every tag the
            # schema actually emits documented.
            "name": "hrm",
            "description": (
                "Authenticated tenant HR operations: employees, departments, "
                "designations, shifts, attendance, leaves, holidays, and payroll."
            ),
        },
    ],
    "POSTPROCESSING_HOOKS": [
        "config.openapi.enforce_operation_descriptions",
    ],
    "SWAGGER_UI_SETTINGS": {
        "persistAuthorization": True,
        "displayOperationId": False,
        "docExpansion": "list",
        "filter": True,
    },
}

EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend"
)
EMAIL_HOST = os.environ.get("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", 587))
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "false").lower() in ("true", "1")
EMAIL_USE_SSL = os.environ.get("EMAIL_USE_SSL", "false").lower() in ("true", "1")
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_TIMEOUT = int(os.environ.get("EMAIL_TIMEOUT", 15))
DEFAULT_FROM_EMAIL = os.environ.get(
    "DEFAULT_FROM_EMAIL", os.environ.get("EMAIL_HOST_USER", "noreply@example.com")
)

# Observability (OpenTelemetry, structlog, Sentry, Prometheus)
OBSERVABILITY_SERVICE_NAME = (
    os.environ.get("OTEL_SERVICE_NAME", "supermart-backend").strip()
    or "supermart-backend"
)
LOG_FORMAT = os.environ.get("LOG_FORMAT", "json").strip().lower()
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").strip().upper()
SENTRY_DSN = os.environ.get("SENTRY_DSN", "").strip()
SENTRY_ENVIRONMENT = (
    os.environ.get("SENTRY_ENVIRONMENT")
    or os.environ.get("DEPLOY_ENV")
    or "local"
).strip()
SENTRY_RELEASE = (
    os.environ.get("SENTRY_RELEASE")
    or os.environ.get("IMAGE_TAG")
    or "dev"
).strip()
GRAFANA_BASE_URL = (
    os.environ.get("GRAFANA_BASE_URL", "https://grafana.musfiqdehan.com")
    .strip()
    .rstrip("/")
)
PROMETHEUS_URL = (
    os.environ.get("PROMETHEUS_URL", "http://prometheus:9090").strip().rstrip("/")
)

from shared.observability.logging import (  # noqa: E402
    build_logging_config,
    configure_structlog,
)

configure_structlog(json_logs=LOG_FORMAT != "console")
LOGGING = build_logging_config(json_logs=LOG_FORMAT != "console", level=LOG_LEVEL)

# Django Channels (WebSockets over existing Redis)
_channels_redis_url = (
    os.environ.get("CHANNELS_REDIS_URL", "").strip()
    or _redis_cache_url
    or os.environ.get("CELERY_BROKER_URL", "").strip()
)
if _channels_redis_url:
    CHANNEL_LAYERS = {
        "default": {
            "BACKEND": "channels_redis.core.RedisChannelLayer",
            "CONFIG": {"hosts": [_channels_redis_url]},
        }
    }
else:
    CHANNEL_LAYERS = {
        "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}
    }

# Web Push (VAPID)
VAPID_PUBLIC_KEY = os.environ.get("VAPID_PUBLIC_KEY", "").strip()
VAPID_PRIVATE_KEY = os.environ.get("VAPID_PRIVATE_KEY", "").strip()
VAPID_CLAIMS_EMAIL = os.environ.get(
    "VAPID_CLAIMS_EMAIL", "mailto:admin@supermart.musfiqdehan.com"
).strip()

# Traefik verified custom domains dynamic YAML path
TRAEFIK_CUSTOM_DOMAINS_FILE = os.environ.get(
    "TRAEFIK_CUSTOM_DOMAINS_FILE", ""
).strip()

# Dedicated key material for encrypting third-party integration credentials at rest.
# Falls back to SECRET_KEY via HKDF-SHA256 if unset.
INTEGRATION_ENCRYPTION_KEY = os.environ.get("INTEGRATION_ENCRYPTION_KEY", "").strip()
