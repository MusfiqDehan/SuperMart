"""Tests for structured JSON logging, OTel trace ID injection, and scrubbing."""

from __future__ import annotations

import io
import json
import logging

import structlog
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from shared.observability.logging import (
    _shared_processors,
    build_logging_config,
    configure_structlog,
)
from shared.observability.scrub import REDACTED


def _capture_json_log(fn) -> dict:
    stream = io.StringIO()
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=_shared_processors(),
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.JSONRenderer(),
        ],
    )
    handler = logging.StreamHandler(stream)
    handler.setFormatter(formatter)

    configure_structlog(json_logs=True)
    test_logger = logging.getLogger("supermart.test.obs")
    test_logger.handlers = [handler]
    test_logger.setLevel(logging.INFO)
    test_logger.propagate = False

    fn(structlog.get_logger("supermart.test.obs"))
    raw = stream.getvalue().strip().splitlines()[-1]
    return json.loads(raw)


def test_build_logging_config_returns_structured_formatter():
    cfg = build_logging_config(json_logs=True, level="INFO")
    assert cfg["handlers"]["console"]["formatter"] == "structured"
    assert cfg["root"]["level"] == "INFO"


def test_structlog_injects_trace_and_span_ids_under_active_span(monkeypatch):
    monkeypatch.setenv("OTEL_SDK_DISABLED", "false")
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(InMemorySpanExporter()))
    tracer = provider.get_tracer("test")

    with tracer.start_as_current_span("unit.span") as span:
        ctx = span.get_span_context()
        expected_trace = format(ctx.trace_id, "032x")
        expected_span = format(ctx.span_id, "016x")

        # Temporarily bind span into current context via opentelemetry trace API
        from opentelemetry import trace as otel_trace

        with otel_trace.use_span(span, end_on_exit=False):
            payload = _capture_json_log(lambda log: log.info("order.created", tenant="demo"))

    assert payload["event"] == "order.created"
    assert payload["tenant"] == "demo"
    assert payload["trace_id"] == expected_trace
    assert payload["span_id"] == expected_span
    assert payload["level"] == "info"
    assert "timestamp" in payload


def test_structlog_scrubs_sensitive_fields_recursively():
    payload = _capture_json_log(
        lambda log: log.info(
            "checkout.attempt",
            password="super-secret-password",
            customer_email="buyer@example.com",
            customer_phone="+8801711000000",
            nested={"bkash_trx_id": "TRX999", "authorization": "Bearer xyz", "amount": 500},
        )
    )
    assert payload["password"] == REDACTED
    assert payload["customer_email"] == REDACTED
    assert payload["customer_phone"] == REDACTED
    assert payload["nested"]["bkash_trx_id"] == REDACTED
    assert payload["nested"]["authorization"] == REDACTED
    assert payload["nested"]["amount"] == 500
