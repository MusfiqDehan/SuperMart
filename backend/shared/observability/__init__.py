"""SuperMart backend observability bootstrap (structlog, OpenTelemetry, Sentry)."""

from __future__ import annotations

import os

from shared.observability.logging import configure_structlog
from shared.observability.otel import init_otel
from shared.observability.sentry import init_sentry

_BOOTSTRAPPED = False


def bootstrap(service_name: str | None = None, *, force: bool = False) -> dict[str, bool]:
    """Idempotent entry point: configure logging, OTel SDK, and Sentry SDK."""
    global _BOOTSTRAPPED
    resolved_service = (
        service_name
        or os.environ.get("OTEL_SERVICE_NAME", "").strip()
        or "supermart-backend"
    )
    os.environ.setdefault("OTEL_SERVICE_NAME", resolved_service)

    json_logs = os.environ.get("LOG_FORMAT", "json").strip().lower() != "console"
    configure_structlog(json_logs=json_logs)

    if _BOOTSTRAPPED and not force:
        return {"otel": False, "sentry": False, "already_bootstrapped": True}

    otel_ok = init_otel(resolved_service, force=force)
    sentry_ok = init_sentry(resolved_service, force=force)
    _BOOTSTRAPPED = True
    return {"otel": otel_ok, "sentry": sentry_ok, "already_bootstrapped": False}


__all__ = ["bootstrap"]
