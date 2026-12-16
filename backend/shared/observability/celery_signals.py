"""Celery worker & beat observability hooks and context propagation."""

from __future__ import annotations

import os
from typing import Any

import sentry_sdk
import structlog
from celery.signals import (
    beat_init,
    before_task_publish,
    task_postrun,
    task_prerun,
    worker_process_init,
)
from opentelemetry import trace

from shared.observability.metrics import record_celery_beat_tick

HEADER_REQUEST_ID = "supermart_request_id"
HEADER_TENANT_SCHEMA = "supermart_tenant_schema"

_IS_BEAT_PROCESS = False


@worker_process_init.connect
def _on_worker_process_init(**_kwargs: Any) -> None:
    from shared.observability import bootstrap

    service = os.environ.get("OTEL_SERVICE_NAME", "supermart-celery-worker")
    bootstrap(service)


@beat_init.connect
def _on_beat_init(**_kwargs: Any) -> None:
    global _IS_BEAT_PROCESS
    _IS_BEAT_PROCESS = True
    from shared.observability import bootstrap

    service = os.environ.get("OTEL_SERVICE_NAME", "supermart-celery-beat")
    bootstrap(service)
    record_celery_beat_tick()


@before_task_publish.connect
def _on_before_task_publish(headers: dict[str, Any] | None = None, **_kwargs: Any) -> None:
    """Propagate request_id and tenant schema from producer into Celery task headers."""
    if _IS_BEAT_PROCESS:
        record_celery_beat_tick()
    if headers is None:
        return
    ctx = structlog.contextvars.get_contextvars()
    request_id = ctx.get("request_id")
    tenant = ctx.get("tenant")
    if request_id and HEADER_REQUEST_ID not in headers:
        headers[HEADER_REQUEST_ID] = str(request_id)
    if tenant and HEADER_TENANT_SCHEMA not in headers:
        headers[HEADER_TENANT_SCHEMA] = str(tenant)


@task_prerun.connect
def _on_task_prerun(
    task_id: str | None = None,
    task: Any = None,
    kwargs: dict[str, Any] | None = None,
    **_extra: Any,
) -> None:
    """Bind task metadata, request_id, and tenant schema to structlog, OTel, and Sentry."""
    req = getattr(task, "request", None)
    headers = getattr(req, "headers", None) or {}
    # Celery can place custom headers either on `request.headers` or directly on `request`.
    request_id = (
        headers.get(HEADER_REQUEST_ID)
        or getattr(req, HEADER_REQUEST_ID, None)
        or ""
    )
    tenant = (
        headers.get(HEADER_TENANT_SCHEMA)
        or getattr(req, HEADER_TENANT_SCHEMA, None)
        or (kwargs or {}).get("schema_name")
        or ""
    )
    task_name = getattr(task, "name", "") or ""

    bound: dict[str, Any] = {}
    if task_id:
        bound["task_id"] = str(task_id)
    if task_name:
        bound["task_name"] = str(task_name)
    if request_id:
        bound["request_id"] = str(request_id)
    if tenant:
        bound["tenant"] = str(tenant)
    if bound:
        structlog.contextvars.bind_contextvars(**bound)

    span = trace.get_current_span()
    if span is not None and span.is_recording():
        if request_id:
            span.set_attribute("http.request_id", str(request_id))
        if tenant:
            span.set_attribute("tenant.schema", str(tenant))
        if task_name:
            span.set_attribute("celery.task_name", str(task_name))

    if tenant:
        sentry_sdk.set_tag("tenant", str(tenant))
    if request_id:
        sentry_sdk.set_tag("request_id", str(request_id))


@task_postrun.connect
def _on_task_postrun(**_kwargs: Any) -> None:
    structlog.contextvars.clear_contextvars()
