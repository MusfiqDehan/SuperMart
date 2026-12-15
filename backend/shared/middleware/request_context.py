"""Request correlation, tenant/user context binding, metrics, and access logging."""

from __future__ import annotations

import time

import sentry_sdk
import structlog
from django.utils.deprecation import MiddlewareMixin

from shared.observability.context import bind_request_context, resolve_request_id
from shared.observability.metrics import record_tenant_request

logger = structlog.get_logger("supermart.http")

_SKIP_ACCESS_LOG_PATHS = ("/api/v1/health/ready/", "/api/v1/health/tenant/", "/healthz")


class RequestContextMiddleware(MiddlewareMixin):
    """Attach X-Request-ID, bind tenant/user context, record tenant RED metrics, and log."""

    def process_request(self, request):
        structlog.contextvars.clear_contextvars()
        request._obs_started = time.monotonic()
        request_id = resolve_request_id(request.META.get("HTTP_X_REQUEST_ID"))
        request.request_id = request_id
        bind_request_context(request, request_id)
        return None

    def process_view(self, request, _view_func, _view_args, _view_kwargs):
        # Re-bind after URL resolution and DRF/Django auth so route & user are populated.
        request_id = getattr(request, "request_id", None) or resolve_request_id(
            request.META.get("HTTP_X_REQUEST_ID")
        )
        request.request_id = request_id
        bind_request_context(request, request_id)
        return None

    def process_response(self, request, response):
        request_id = getattr(request, "request_id", None) or resolve_request_id(
            request.META.get("HTTP_X_REQUEST_ID")
        )
        # Re-bind once more after DRF JWT authentication ran inside the view.
        ctx = bind_request_context(request, request_id)
        response["X-Request-ID"] = request_id

        started = getattr(request, "_obs_started", None)
        duration_s = (time.monotonic() - started) if started is not None else 0.0
        duration_ms = round(duration_s * 1000.0, 1)
        path = getattr(request, "path", "") or ""
        status_code = int(getattr(response, "status_code", 200))

        try:
            if path.startswith("/api/") and path not in _SKIP_ACCESS_LOG_PATHS:
                record_tenant_request(
                    tenant=ctx.get("tenant"),
                    status_code=status_code,
                    duration_seconds=duration_s,
                )
                logger.info(
                    "http.request",
                    method=request.method,
                    path=path,
                    status=status_code,
                    duration_ms=duration_ms,
                )
        finally:
            structlog.contextvars.clear_contextvars()
            sentry_sdk.set_user(None)
        return response

    def process_exception(self, request, _exception):
        # Keep context bound so Django/Sentry exception handlers see tenant/request_id.
        request_id = getattr(request, "request_id", None)
        if request_id:
            bind_request_context(request, request_id)
        return None
