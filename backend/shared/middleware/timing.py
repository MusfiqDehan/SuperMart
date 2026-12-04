"""Log duration of API requests so slow endpoints are visible without a profiler."""

from __future__ import annotations

import logging
import time

from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger("supermart.timing")

# Always emit a duration line for these hot paths, even when they are fast.
_ALWAYS_LOG_PREFIXES = (
    "/api/v1/access/me/",
    "/api/v1/pos/products/",
    "/api/v1/pos/checkout/",
    "/api/v1/inventory/stock-levels/",
    "/api/v1/inventory/dashboard/",
    "/api/v1/branches/",
)

_SLOW_MS = 200


class TimingMiddleware(MiddlewareMixin):
    """Attach process time and log slow or hot-path API requests."""

    def process_request(self, request):
        request._supermart_timing_started = time.monotonic()
        return None

    def process_response(self, request, response):
        started = getattr(request, "_supermart_timing_started", None)
        if started is None:
            return response
        elapsed_ms = (time.monotonic() - started) * 1000
        response["X-Response-Time-Ms"] = f"{elapsed_ms:.1f}"
        path = getattr(request, "path", "") or ""
        if not path.startswith("/api/"):
            return response
        always = path.startswith(_ALWAYS_LOG_PREFIXES)
        if always or elapsed_ms >= _SLOW_MS:
            logger.info(
                "api_timing method=%s path=%s status=%s duration_ms=%.1f",
                request.method,
                path,
                getattr(response, "status_code", ""),
                elapsed_ms,
            )
        return response
