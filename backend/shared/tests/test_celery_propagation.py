"""Tests for Celery task request_id & tenant schema context propagation."""

from __future__ import annotations

import structlog
from celery import shared_task

from shared.observability import celery_signals


@shared_task
def _echo_bound_context(schema_name: str = "") -> dict:
    return dict(structlog.contextvars.get_contextvars())


def test_celery_before_publish_and_prerun_propagate_context():
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(
        request_id="req-celery-9999",
        tenant="demo",
    )
    headers: dict = {}
    celery_signals._on_before_task_publish(headers=headers)

    assert headers[celery_signals.HEADER_REQUEST_ID] == "req-celery-9999"
    assert headers[celery_signals.HEADER_TENANT_SCHEMA] == "demo"

    # Simulate worker execution in a clean context receiving those headers.
    structlog.contextvars.clear_contextvars()

    class _FakeReq:
        pass

    fake_req = _FakeReq()
    fake_req.headers = headers  # type: ignore[attr-defined]

    class _FakeTask:
        name = "supermart.test.echo"
        request = fake_req

    celery_signals._on_task_prerun(task_id="task-123", task=_FakeTask(), kwargs={})
    bound = structlog.contextvars.get_contextvars()
    assert bound["request_id"] == "req-celery-9999"
    assert bound["tenant"] == "demo"
    assert bound["task_id"] == "task-123"
    assert bound["task_name"] == "supermart.test.echo"

    celery_signals._on_task_postrun()
    assert structlog.contextvars.get_contextvars() == {}


def test_eager_task_inherits_schema_name_kwarg():
    structlog.contextvars.clear_contextvars()
    result = _echo_bound_context.apply(kwargs={"schema_name": "demo"}).get()
    assert result.get("tenant") == "demo"
    assert structlog.contextvars.get_contextvars() == {}
