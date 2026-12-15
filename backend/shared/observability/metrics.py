"""Low-cardinality OpenTelemetry metrics for SuperMart.

Cardinality invariant:
- Tenant schema appears ONLY as a label on `supermart_tenant_requests_total`
  and `supermart_tenant_request_duration_seconds`.
- All other metrics use bounded enum labels (`outcome`, `gateway`, `portal`,
  `consumer`). Never pass user IDs, order IDs, emails, or raw URL paths.
"""

from __future__ import annotations

import re
from functools import lru_cache

from opentelemetry import metrics

_METER_NAME = "supermart.observability"
_SAFE_LABEL_RE = re.compile(r"[^a-z0-9_-]+")

_ALLOWED_OUTCOMES = frozenset({"success", "failure", "cancelled", "rejected"})
_ALLOWED_PORTALS = frozenset({"tenant", "storefront", "platform"})
_ALLOWED_GATEWAYS = frozenset(
    {"sslcommerz", "bkash_merchant", "bkash_personal", "stripe", "cash", "other"}
)


def _sanitize_tenant(schema: str | None) -> str:
    raw = (schema or "public").strip().lower()[:63]
    cleaned = _SAFE_LABEL_RE.sub("_", raw).strip("_")
    return cleaned or "public"


def _status_class(status_code: int) -> str:
    if 100 <= status_code < 600:
        return f"{status_code // 100}xx"
    return "unknown"


@lru_cache(maxsize=1)
def _instruments() -> dict[str, object]:
    meter = metrics.get_meter(_METER_NAME)
    return {
        "tenant_requests": meter.create_counter(
            name="supermart_tenant_requests_total",
            description="HTTP API requests per tenant and status class.",
            unit="1",
        ),
        "tenant_request_duration": meter.create_histogram(
            name="supermart_tenant_request_duration_seconds",
            description="HTTP API request duration per tenant in seconds.",
            unit="s",
        ),
        "pos_checkouts": meter.create_counter(
            name="supermart_pos_checkouts_total",
            description="POS checkout attempts by outcome.",
            unit="1",
        ),
        "pos_checkout_duration": meter.create_histogram(
            name="supermart_pos_checkout_duration_seconds",
            description="POS checkout service duration in seconds.",
            unit="s",
        ),
        "storefront_orders": meter.create_counter(
            name="supermart_storefront_orders_total",
            description="Storefront checkout orders by outcome.",
            unit="1",
        ),
        "payment_attempts": meter.create_counter(
            name="supermart_payment_attempts_total",
            description="Payment gateway attempts by gateway and outcome.",
            unit="1",
        ),
        "tenant_signups": meter.create_counter(
            name="supermart_tenant_signups_total",
            description="Tenant self-registration attempts by outcome.",
            unit="1",
        ),
        "login_failures": meter.create_counter(
            name="supermart_login_failures_total",
            description="Authentication failures by portal.",
            unit="1",
        ),
        "stock_alerts": meter.create_counter(
            name="supermart_stock_alerts_total",
            description="Low-stock alert notifications emitted.",
            unit="1",
        ),
        "ws_connections": meter.create_up_down_counter(
            name="supermart_ws_connections",
            description="Active Django Channels WebSocket connections.",
            unit="1",
        ),
        "celery_beat_ticks": meter.create_counter(
            name="supermart_celery_beat_tick_total",
            description="Celery Beat scheduler heartbeat ticks.",
            unit="1",
        ),
    }


def reset_instruments_cache() -> None:
    """Clear cached instruments (used after swapping MeterProvider in tests/bootstrap)."""
    _instruments.cache_clear()


def record_tenant_request(
    *, tenant: str | None, status_code: int, duration_seconds: float
) -> None:
    inst = _instruments()
    safe_tenant = _sanitize_tenant(tenant)
    inst["tenant_requests"].add(  # type: ignore[attr-defined]
        1,
        {"tenant": safe_tenant, "status_class": _status_class(status_code)},
    )
    inst["tenant_request_duration"].record(  # type: ignore[attr-defined]
        max(0.0, float(duration_seconds)),
        {"tenant": safe_tenant},
    )


def record_pos_checkout(
    *, outcome: str, duration_seconds: float | None = None
) -> None:
    inst = _instruments()
    safe_outcome = outcome if outcome in _ALLOWED_OUTCOMES else "failure"
    inst["pos_checkouts"].add(1, {"outcome": safe_outcome})  # type: ignore[attr-defined]
    if duration_seconds is not None:
        inst["pos_checkout_duration"].record(  # type: ignore[attr-defined]
            max(0.0, float(duration_seconds)),
            {"outcome": safe_outcome},
        )


def record_storefront_order(*, outcome: str) -> None:
    inst = _instruments()
    safe_outcome = outcome if outcome in _ALLOWED_OUTCOMES else "failure"
    inst["storefront_orders"].add(1, {"outcome": safe_outcome})  # type: ignore[attr-defined]


def record_payment_attempt(*, gateway: str, outcome: str) -> None:
    inst = _instruments()
    gw = (gateway or "other").strip().lower()
    safe_gw = gw if gw in _ALLOWED_GATEWAYS else "other"
    safe_outcome = outcome if outcome in _ALLOWED_OUTCOMES else "failure"
    inst["payment_attempts"].add(  # type: ignore[attr-defined]
        1, {"gateway": safe_gw, "outcome": safe_outcome}
    )


def record_tenant_signup(*, outcome: str) -> None:
    inst = _instruments()
    safe_outcome = outcome if outcome in _ALLOWED_OUTCOMES else "failure"
    inst["tenant_signups"].add(1, {"outcome": safe_outcome})  # type: ignore[attr-defined]


def record_login_failure(*, portal: str) -> None:
    inst = _instruments()
    safe_portal = portal if portal in _ALLOWED_PORTALS else "tenant"
    inst["login_failures"].add(1, {"portal": safe_portal})  # type: ignore[attr-defined]


def record_stock_alert(count: int = 1) -> None:
    inst = _instruments()
    inst["stock_alerts"].add(max(1, int(count)))  # type: ignore[attr-defined]


def record_ws_connection_delta(*, consumer: str, delta: int) -> None:
    inst = _instruments()
    safe_consumer = "platform" if consumer == "platform" else "tenant"
    inst["ws_connections"].add(int(delta), {"consumer": safe_consumer})  # type: ignore[attr-defined]


def record_celery_beat_tick() -> None:
    inst = _instruments()
    inst["celery_beat_ticks"].add(1)  # type: ignore[attr-defined]
