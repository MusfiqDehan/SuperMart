"""Tests for RequestContextMiddleware request-id, context binding, and cleanup."""

from __future__ import annotations

import pytest
import structlog
from django.http import HttpResponse
from django.test import RequestFactory

from shared.middleware.request_context import RequestContextMiddleware
from shared.observability.context import resolve_request_id


def test_resolve_request_id_validates_and_falls_back():
    assert resolve_request_id("req-12345678-abc") == "req-12345678-abc"
    # Too short or unsafe chars -> new UUID4 hex
    generated_short = resolve_request_id("short")
    assert len(generated_short) == 32
    generated_bad = resolve_request_id("bad\r\nheader-injection")
    assert len(generated_bad) == 32
    assert "\r" not in generated_bad


@pytest.mark.django_db
def test_request_context_middleware_echoes_request_id_and_clears_contextvars():
    factory = RequestFactory()
    captured_ctx: dict = {}

    def inner_view(request):
        captured_ctx.update(structlog.contextvars.get_contextvars())
        return HttpResponse("ok", status=200)

    mw = RequestContextMiddleware(inner_view)
    req = factory.get("/api/v1/health/tenant/", HTTP_X_REQUEST_ID="trace-req-123456")
    resp = mw(req)

    assert resp.status_code == 200
    assert resp["X-Request-ID"] == "trace-req-123456"
    assert captured_ctx.get("request_id") == "trace-req-123456"
    assert captured_ctx.get("tenant") == "public"
    # Contextvars must be cleared after response finishes so next request is isolated.
    assert structlog.contextvars.get_contextvars() == {}


@pytest.mark.django_db
def test_request_context_middleware_generates_id_when_missing():
    factory = RequestFactory()
    mw = RequestContextMiddleware(lambda _req: HttpResponse("ok", status=200))
    req = factory.get("/api/v1/health/tenant/")
    resp = mw(req)
    assert "X-Request-ID" in resp
    assert len(resp["X-Request-ID"]) == 32
