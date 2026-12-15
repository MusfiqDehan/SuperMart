"""OpenTelemetry tracing and connection metrics mixin for Django Channels consumers."""

from __future__ import annotations

from urllib.parse import parse_qs

import structlog
from opentelemetry import propagate, trace
from opentelemetry.trace import SpanKind

from shared.observability.metrics import record_ws_connection_delta

_tracer = trace.get_tracer("supermart.channels")


def _extract_ws_carrier(scope: dict) -> dict[str, str]:
    carrier: dict[str, str] = {}
    for key, val in scope.get("headers") or []:
        try:
            k = key.decode("latin-1").lower()
            v = val.decode("latin-1")
        except Exception:
            continue
        if k in ("traceparent", "tracestate", "baggage", "x-request-id"):
            carrier[k] = v
    raw_qs = scope.get("query_string") or b""
    if raw_qs and "traceparent" not in carrier:
        try:
            parsed = parse_qs(raw_qs.decode("utf-8", errors="ignore"))
            if parsed.get("traceparent"):
                carrier["traceparent"] = parsed["traceparent"][0]
        except Exception:
            pass
    return carrier


class TracedConsumerMixin:
    """Wrap AsyncJsonWebsocketConsumer lifecycle hooks with OTel spans & metrics."""

    ws_consumer_kind: str = "tenant"
    _ws_connected_counted: bool = False

    async def websocket_connect(self, message):
        carrier = _extract_ws_carrier(self.scope)
        parent_ctx = propagate.extract(carrier)
        path = str(self.scope.get("path", "") or "/ws/")
        with _tracer.start_as_current_span(
            f"ws.connect {self.ws_consumer_kind}",
            context=parent_ctx,
            kind=SpanKind.SERVER,
            attributes={
                "ws.consumer": self.ws_consumer_kind,
                "url.path": path,
            },
        ) as span:
            try:
                result = await super().websocket_connect(message)  # type: ignore[misc]
                if getattr(self, "group_name", None):
                    self._ws_connected_counted = True
                    record_ws_connection_delta(consumer=self.ws_consumer_kind, delta=1)
                    span.set_attribute("ws.group", str(self.group_name))
                return result
            except Exception as exc:
                span.record_exception(exc)
                raise

    async def websocket_receive(self, message):
        with _tracer.start_as_current_span(
            f"ws.receive {self.ws_consumer_kind}",
            kind=SpanKind.SERVER,
            attributes={
                "ws.consumer": self.ws_consumer_kind,
                "ws.group": str(getattr(self, "group_name", "") or ""),
            },
        ) as span:
            try:
                return await super().websocket_receive(message)  # type: ignore[misc]
            except Exception as exc:
                span.record_exception(exc)
                raise

    async def websocket_disconnect(self, message):
        try:
            with _tracer.start_as_current_span(
                f"ws.disconnect {self.ws_consumer_kind}",
                kind=SpanKind.SERVER,
                attributes={"ws.consumer": self.ws_consumer_kind},
            ):
                return await super().websocket_disconnect(message)  # type: ignore[misc]
        finally:
            if self._ws_connected_counted:
                self._ws_connected_counted = False
                record_ws_connection_delta(consumer=self.ws_consumer_kind, delta=-1)
            structlog.contextvars.clear_contextvars()
