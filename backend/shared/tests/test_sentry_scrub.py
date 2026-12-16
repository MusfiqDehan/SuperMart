"""Tests for Sentry before_send PII scrubber (Moderate policy Q7)."""

from __future__ import annotations

from opentelemetry import trace as otel_trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from shared.observability.scrub import REDACTED, scrub_sentry_event


def test_sentry_scrub_strips_body_cookies_headers_but_keeps_user_contact(monkeypatch):
    monkeypatch.setenv("OTEL_SDK_DISABLED", "false")
    event = {
        "request": {
            "url": "https://demo.supermart.musfiqdehan.com/api/v1/pos/checkout/",
            "data": {"password": "secret", "card_number": "4111"},
            "cookies": {"access_token": "jwt-value"},
            "headers": {
                "Authorization": "Bearer super-secret",
                "Cookie": "sessionid=abc",
                "User-Agent": "SuperMart-Test/1.0",
                "X-Request-ID": "req-12345678",
            },
        },
        "user": {
            "id": "usr-42",
            "email": "customer@example.com",
            "phone": "+8801711111111",
        },
        "extra": {
            "bkash_trx_id": "TRX-SECRET",
            "order_total": 1200,
        },
        "breadcrumbs": {
            "values": [
                {"data": {"otp": "123456", "step": "verify"}},
            ]
        },
    }

    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(InMemorySpanExporter()))
    tracer = provider.get_tracer("test-sentry")

    with tracer.start_as_current_span("checkout.request") as span:
        expected_trace_id = format(span.get_span_context().trace_id, "032x")
        with otel_trace.use_span(span, end_on_exit=False):
            cleaned = scrub_sentry_event(event, {})

    assert "data" not in cleaned["request"]
    assert "cookies" not in cleaned["request"]
    assert cleaned["request"]["headers"]["Authorization"] == REDACTED
    assert cleaned["request"]["headers"]["Cookie"] == REDACTED
    assert cleaned["request"]["headers"]["User-Agent"] == "SuperMart-Test/1.0"
    assert cleaned["extra"]["bkash_trx_id"] == REDACTED
    assert cleaned["extra"]["order_total"] == 1200
    assert cleaned["breadcrumbs"]["values"][0]["data"]["otp"] == REDACTED
    assert cleaned["breadcrumbs"]["values"][0]["data"]["step"] == "verify"

    # Q7 Moderate PII: keep user id/email/phone for support lookup.
    assert cleaned["user"]["id"] == "usr-42"
    assert cleaned["user"]["email"] == "customer@example.com"
    assert cleaned["user"]["phone"] == "+8801711111111"

    # Active OTel trace correlation attached.
    assert cleaned["tags"]["trace_id"] == expected_trace_id
    assert expected_trace_id in cleaned["contexts"]["otel"]["trace_url"]
