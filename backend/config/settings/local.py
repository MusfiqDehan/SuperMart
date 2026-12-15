"""Local development settings."""

from .base import *  # noqa: F403

DEBUG = True

# Silk records every request/response body plus every SQL query into the database,
# and the debug toolbar keeps full payloads of recent requests in process memory.
# Both were unconditionally on, for API traffic too, which is a large part of why
# the local stack grew until the machine started swapping. They are opt-in now.
ENABLE_SILK = os.environ.get("ENABLE_SILK", "false").lower() in (  # noqa: F405
    "true",
    "1",
)
ENABLE_DEBUG_TOOLBAR = os.environ.get(  # noqa: F405
    "ENABLE_DEBUG_TOOLBAR", "false"
).lower() in ("true", "1")

EMAIL_BACKEND = os.environ.get(  # noqa: F405
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend",
)

_DEV_APPS = []
if ENABLE_DEBUG_TOOLBAR:
    _DEV_APPS.append("debug_toolbar")
if ENABLE_SILK:
    _DEV_APPS.append("silk")

SHARED_APPS = list(SHARED_APPS) + _DEV_APPS  # noqa: F405
INSTALLED_APPS = list(SHARED_APPS) + [
    app for app in TENANT_APPS if app not in SHARED_APPS  # noqa: F405
]
INSTALLED_APPS += ["shared.testapp.apps.SharedTestappConfig"]
TENANT_APPS = list(TENANT_APPS) + [  # noqa: F405
    "shared.testapp.apps.SharedTestappConfig"
]

_DEV_MIDDLEWARE = []
if ENABLE_DEBUG_TOOLBAR:
    _DEV_MIDDLEWARE.append("debug_toolbar.middleware.DebugToolbarMiddleware")
if ENABLE_SILK:
    _DEV_MIDDLEWARE.append("silk.middleware.SilkyMiddleware")

MIDDLEWARE = [
    "apps.tenancy.middleware.MobileAwareTenantMainMiddleware",
    "apps.tenancy.middleware.TenantReadOnlyMiddleware",
    "shared.middleware.request_context.RequestContextMiddleware",
    "shared.middleware.timezone.TimezoneMiddleware",
    *_DEV_MIDDLEWARE,
    *[
        middleware
        for middleware in MIDDLEWARE  # noqa: F405
        if middleware
        not in {
            "apps.tenancy.middleware.MobileAwareTenantMainMiddleware",
            "apps.tenancy.middleware.TenantReadOnlyMiddleware",
            "shared.middleware.request_context.RequestContextMiddleware",
            "shared.middleware.timezone.TimezoneMiddleware",
        }
    ],
]

LOG_FORMAT = os.environ.get("LOG_FORMAT", "console").strip().lower()  # noqa: F405
configure_structlog(json_logs=LOG_FORMAT != "console")  # noqa: F405
LOGGING = build_logging_config(json_logs=LOG_FORMAT != "console", level=LOG_LEVEL)  # noqa: F405

INTERNAL_IPS = ["127.0.0.1", "localhost"]
if is_running_in_docker():  # noqa: F405
    INTERNAL_IPS += [
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
    ]

DEBUG_TOOLBAR_CONFIG = {
    # Never for /api/ — the toolbar retains whole request payloads per API call, and
    # the API is the bulk of local traffic. Browsable pages still get the toolbar.
    "SHOW_TOOLBAR_CALLBACK": lambda request: (
        ENABLE_DEBUG_TOOLBAR and not request.path.startswith("/api/")
    ),
    # Silk uses cProfile when SILKY_PYTHON_PROFILER is enabled; Python allows
    # only one active profiler per process, so disable the duplicate debug-toolbar panel.
    "DISABLE_PANELS": [
        "debug_toolbar.panels.profiling.ProfilingPanel",
    ],
}

# cProfile is process-global. With Daphne/ASGI, concurrent requests in the same
# worker raise "Another profiling tool is already active". Keep SQL/request
# profiling in Silk; opt into cProfile only for single-threaded runserver.
SILKY_PYTHON_PROFILER = (
    os.environ.get("SILKY_PYTHON_PROFILER", "false").lower() == "true"  # noqa: F405
)
SILKY_AUTHENTICATION = False
SILKY_AUTHORISATION = False
SILKY_META = True
# Bound what Silk retains: it stores request/response bodies and every query, and
# nothing pruned the table, so postgres_data_local grew without limit.
SILKY_INTERCEPT_PERCENT = int(
    os.environ.get("SILKY_INTERCEPT_PERCENT", "25")  # noqa: F405
)
SILKY_MAX_RECORDED_REQUESTS = 1000
SILKY_MAX_RECORDED_REQUESTS_CHECK_PERCENT = 10
SILKY_MAX_REQUEST_BODY_SIZE = 1024  # KB
SILKY_MAX_RESPONSE_BODY_SIZE = 1024  # KB
