"""OpenTelemetry TracerProvider, MeterProvider, and library auto-instrumentation."""

from __future__ import annotations

import logging
import os
from typing import Any

from opentelemetry import metrics, trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import MetricExporter, PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SimpleSpanProcessor,
    SpanExporter,
)
from opentelemetry.sdk.trace.sampling import ALWAYS_ON, ParentBased

from shared.observability.metrics import reset_instruments_cache

logger = logging.getLogger(__name__)

_INITIALIZED = False


def is_otel_disabled() -> bool:
    return os.environ.get("OTEL_SDK_DISABLED", "false").strip().lower() in (
        "true",
        "1",
        "yes",
    )


def _build_resource(service_name: str) -> Resource:
    attrs: dict[str, Any] = {
        "service.name": service_name,
        "service.namespace": "supermart",
        "service.version": (
            os.environ.get("SENTRY_RELEASE")
            or os.environ.get("IMAGE_TAG")
            or "dev"
        ),
        "deployment.environment": (
            os.environ.get("SENTRY_ENVIRONMENT")
            or os.environ.get("DEPLOY_ENV")
            or "local"
        ),
    }
    return Resource.create(attrs)


def _django_response_hook(span: Any, request: Any, response: Any) -> None:
    if span is None or not span.is_recording():
        return
    tenant = getattr(request, "tenant", None)
    schema = getattr(tenant, "schema_name", None)
    if schema:
        span.set_attribute("tenant.schema", str(schema))
    tenant_id = getattr(tenant, "id", None)
    if tenant_id:
        span.set_attribute("tenant.id", str(tenant_id))
    request_id = getattr(request, "request_id", None)
    if request_id:
        span.set_attribute("http.request_id", str(request_id))
    resolver_match = getattr(request, "resolver_match", None)
    if resolver_match and getattr(resolver_match, "route", None):
        span.set_attribute("http.route", "/" + str(resolver_match.route).lstrip("/"))


def _instrument_libraries() -> None:
    try:
        from opentelemetry.instrumentation.django import DjangoInstrumentor

        if not DjangoInstrumentor().is_instrumented_by_opentelemetry:
            DjangoInstrumentor().instrument(
                excluded_urls="api/v1/health/.*,healthz",
                response_hook=_django_response_hook,
            )
    except Exception:
        logger.debug("DjangoInstrumentor skipped", exc_info=True)

    try:
        from opentelemetry.instrumentation.psycopg import PsycopgInstrumentor

        if not PsycopgInstrumentor().is_instrumented_by_opentelemetry:
            # Strict PII: never capture SQL query parameter values.
            PsycopgInstrumentor().instrument(
                enable_commenter=False,
                skip_dep_check=True,
            )
    except Exception:
        logger.debug("PsycopgInstrumentor skipped", exc_info=True)

    try:
        from opentelemetry.instrumentation.redis import RedisInstrumentor

        if not RedisInstrumentor().is_instrumented_by_opentelemetry:
            RedisInstrumentor().instrument()
    except Exception:
        logger.debug("RedisInstrumentor skipped", exc_info=True)

    try:
        from opentelemetry.instrumentation.celery import CeleryInstrumentor

        if not CeleryInstrumentor().is_instrumented_by_opentelemetry:
            CeleryInstrumentor().instrument()
    except Exception:
        logger.debug("CeleryInstrumentor skipped", exc_info=True)

    try:
        from opentelemetry.instrumentation.urllib import URLLibInstrumentor

        if not URLLibInstrumentor().is_instrumented_by_opentelemetry:
            URLLibInstrumentor().instrument()
    except Exception:
        logger.debug("URLLibInstrumentor skipped", exc_info=True)


def init_otel(
    service_name: str,
    *,
    span_exporter: SpanExporter | None = None,
    metric_exporter: MetricExporter | None = None,
    force: bool = False,
) -> bool:
    """Initialize OTel tracing, metrics, and library auto-instrumentation.

    Returns True if initialized, False if disabled or already initialized.
    """
    global _INITIALIZED
    if _INITIALIZED and not force:
        return False
    if is_otel_disabled() and not force:
        return False

    resource = _build_resource(service_name)
    endpoint = os.environ.get(
        "OTEL_EXPORTER_OTLP_ENDPOINT", "http://otel-collector:4317"
    ).strip()

    if span_exporter is None:
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
            OTLPSpanExporter,
        )

        span_exporter = OTLPSpanExporter(
            endpoint=endpoint,
            insecure=endpoint.startswith("http://"),
        )
        span_processor = BatchSpanProcessor(span_exporter)
    else:
        span_processor = SimpleSpanProcessor(span_exporter)

    # Always sample at the SDK; the shared OTel Collector performs tail sampling.
    tracer_provider = TracerProvider(
        resource=resource,
        sampler=ParentBased(ALWAYS_ON),
    )
    tracer_provider.add_span_processor(span_processor)
    trace.set_tracer_provider(tracer_provider)

    if metric_exporter is None:
        from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import (
            OTLPMetricExporter,
        )

        metric_exporter = OTLPMetricExporter(
            endpoint=endpoint,
            insecure=endpoint.startswith("http://"),
        )

    metric_reader = PeriodicExportingMetricReader(
        metric_exporter,
        export_interval_millis=int(
            os.environ.get("OTEL_METRIC_EXPORT_INTERVAL", "15000")
        ),
    )
    meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
    metrics.set_meter_provider(meter_provider)
    reset_instruments_cache()

    _instrument_libraries()
    _INITIALIZED = True
    return True


def wrap_asgi_application(app: Any) -> Any:
    """Wrap Django's ASGI HTTP application with OTel ASGI middleware when enabled."""
    if is_otel_disabled():
        return app
    try:
        from opentelemetry.instrumentation.asgi import OpenTelemetryMiddleware
        from opentelemetry.util.http import parse_excluded_urls

        return OpenTelemetryMiddleware(
            app,
            excluded_urls=parse_excluded_urls("api/v1/health/.*,healthz"),
        )
    except Exception:
        logger.debug("OpenTelemetryMiddleware ASGI wrap skipped", exc_info=True)
        return app
