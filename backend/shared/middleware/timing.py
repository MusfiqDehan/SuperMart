"""Attach X-Response-Time-Ms header to API responses.

Structured access logging (including duration_ms) now lives in
`shared.middleware.request_context.RequestContextMiddleware`.
"""

from __future__ import annotations

import time

from django.utils.deprecation import MiddlewareMixin


class TimingMiddleware(MiddlewareMixin):
    """Attach process time header without emitting duplicate log lines."""

    def process_request(self, request):
        request._supermart_timing_started = time.monotonic()
        return None

    def process_response(self, request, response):
        started = getattr(request, "_supermart_timing_started", None)
        if started is None:
            return response
        elapsed_ms = (time.monotonic() - started) * 1000
        response["X-Response-Time-Ms"] = f"{elapsed_ms:.1f}"
        return response
