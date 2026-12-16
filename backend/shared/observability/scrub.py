"""Shared PII and secret scrubbing for structlog, OpenTelemetry, and Sentry."""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any

from opentelemetry import trace

REDACTED = "[REDACTED]"

# Fragments matched case-insensitively against dict/header keys.
SENSITIVE_KEY_FRAGMENTS: tuple[str, ...] = (
    "password",
    "passwd",
    "token",
    "secret",
    "authorization",
    "cookie",
    "otp",
    "pin",
    "card",
    "cvv",
    "bkash",
    "trx",
    "address",
    "phone",
    "email",
    "api_key",
    "apikey",
    "x-api-key",
    "sessionid",
)

# Structural observability fields that must never be scrubbed.
_SAFE_KEYS: frozenset[str] = frozenset(
    {
        "event",
        "timestamp",
        "level",
        "logger",
        "service",
        "trace_id",
        "span_id",
        "request_id",
        "tenant",
        "tenant_id",
        "method",
        "route",
        "path",
        "status",
        "duration_ms",
        "user_id",
        "role",
        "task_id",
        "task_name",
        "exception",
        "exc_info",
        "stack_info",
    }
)


def is_sensitive_key(key: str) -> bool:
    lowered = str(key).lower().strip()
    if lowered in _SAFE_KEYS:
        return False
    return any(fragment in lowered for fragment in SENSITIVE_KEY_FRAGMENTS)


def scrub_value(value: Any, *, max_depth: int = 6, _depth: int = 0) -> Any:
    if _depth >= max_depth:
        return value
    if isinstance(value, Mapping):
        cleaned: dict[str, Any] = {}
        for k, v in value.items():
            key_str = str(k)
            if is_sensitive_key(key_str):
                cleaned[key_str] = REDACTED
            else:
                cleaned[key_str] = scrub_value(
                    v, max_depth=max_depth, _depth=_depth + 1
                )
        return cleaned
    if isinstance(value, list):
        return [
            scrub_value(item, max_depth=max_depth, _depth=_depth + 1) for item in value
        ]
    if isinstance(value, tuple):
        return tuple(
            scrub_value(item, max_depth=max_depth, _depth=_depth + 1) for item in value
        )
    return value


def scrub_structlog_event(_logger: Any, _method_name: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    """Structlog processor that redacts sensitive fields before serialization."""
    for key in list(event_dict.keys()):
        if is_sensitive_key(key):
            event_dict[key] = REDACTED
        elif isinstance(event_dict[key], (Mapping, list, tuple)):
            event_dict[key] = scrub_value(event_dict[key])
    return event_dict


def current_trace_ids() -> tuple[str, str]:
    """Return active (trace_id, span_id) hex strings or ('', '')."""
    span = trace.get_current_span()
    if span is None:
        return "", ""
    ctx = span.get_span_context()
    if ctx is None or not ctx.is_valid:
        return "", ""
    return format(ctx.trace_id, "032x"), format(ctx.span_id, "016x")


def build_tempo_trace_url(trace_id: str) -> str:
    base = (
        os.environ.get("GRAFANA_BASE_URL", "https://grafana.musfiqdehan.com")
        .strip()
        .rstrip("/")
    )
    if not trace_id or not base:
        return ""
    return (
        f"{base}/explore?schemaVersion=1&panes="
        f"%7B%22a%22%3A%7B%22datasource%22%3A%22tempo%22%2C%22queries%22%3A%5B%7B"
        f"%22queryType%22%3A%22traceql%22%2C%22query%22%3A%22{trace_id}%22%7D%5D%7D%7D"
    )


def scrub_sentry_event(event: dict[str, Any], _hint: dict[str, Any]) -> dict[str, Any]:
    """Sentry before_send hook implementing the Moderate PII policy (Q7).

    - Strips request bodies, cookies, and sensitive headers.
    - Scrubs sensitive keys in extra/breadcrumbs.
    - Preserves `event['user']` (id/email/phone) so support can look up customers.
    - Attaches active OTel trace_id tag and Grafana Tempo deep-link context.
    """
    req = event.get("request")
    if isinstance(req, dict):
        req.pop("data", None)
        req.pop("cookies", None)
        headers = req.get("headers")
        if isinstance(headers, Mapping):
            req["headers"] = {
                str(k): (REDACTED if is_sensitive_key(str(k)) else v)
                for k, v in headers.items()
            }

    extra = event.get("extra")
    if isinstance(extra, Mapping):
        event["extra"] = scrub_value(extra)

    breadcrumbs = event.get("breadcrumbs")
    if isinstance(breadcrumbs, dict) and isinstance(breadcrumbs.get("values"), list):
        for crumb in breadcrumbs["values"]:
            if isinstance(crumb, dict) and isinstance(crumb.get("data"), Mapping):
                crumb["data"] = scrub_value(crumb["data"])

    trace_id, span_id = current_trace_ids()
    tags = event.setdefault("tags", {})
    if trace_id and "trace_id" not in tags:
        tags["trace_id"] = trace_id
    if trace_id:
        contexts = event.setdefault("contexts", {})
        otel_ctx = contexts.setdefault("otel", {})
        otel_ctx["trace_id"] = trace_id
        if span_id:
            otel_ctx["span_id"] = span_id
        trace_url = build_tempo_trace_url(trace_id)
        if trace_url:
            otel_ctx["trace_url"] = trace_url

    return event
