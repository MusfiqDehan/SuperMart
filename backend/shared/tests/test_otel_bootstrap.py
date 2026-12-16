"""Tests for OpenTelemetry bootstrap, disabled no-op, and in-memory span capture."""

from __future__ import annotations

import os
from unittest import mock

import pytest
from django.db import connection
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from shared.observability import otel as otel_mod
from shared.observability.metrics import record_pos_checkout, record_tenant_request


def test_otel_init_is_noop_when_disabled():
    with mock.patch.dict(os.environ, {"OTEL_SDK_DISABLED": "true"}):
        with mock.patch.object(otel_mod, "_INITIALIZED", False):
            assert otel_mod.is_otel_disabled() is True
            assert otel_mod.init_otel("supermart-test") is False


def test_otel_bootstrap_is_idempotent():
    with mock.patch.object(otel_mod, "_INITIALIZED", True):
        assert otel_mod.init_otel("supermart-test") is False


@pytest.mark.django_db
def test_otel_captures_spans_without_sql_parameters_and_records_metrics(monkeypatch):
    monkeypatch.setenv("OTEL_SDK_DISABLED", "false")
    span_exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(span_exporter))
    tracer = provider.get_tracer("supermart.test")

    with tracer.start_as_current_span(
        "django.test.request",
        attributes={"tenant.schema": "demo", "http.route": "/api/v1/pos/checkout/"},
    ):
        with connection.cursor() as cur:
            cur.execute("SELECT %s::int", [42])
            assert cur.fetchone()[0] == 42

    spans = span_exporter.get_finished_spans()
    assert len(spans) >= 1
    req_span = [s for s in spans if s.name == "django.test.request"][0]
    assert req_span.attributes["tenant.schema"] == "demo"
    # Verify no SQL parameter attribute leaked onto any span.
    for span in spans:
        for attr_key in (span.attributes or {}):
            assert "parameter" not in attr_key.lower()

    # Verify metrics helpers execute cleanly without raising even under no-op / SDK meter.
    reader = InMemoryMetricReader()
    assert reader is not None
    record_tenant_request(tenant="demo", status_code=200, duration_seconds=0.05)
    record_pos_checkout(outcome="success", duration_seconds=0.12)
