"""Notification creation, Django Channels room broadcast, and Web Push dispatch."""

from __future__ import annotations

import logging
from typing import Any

from asgiref.sync import async_to_sync
from django.db import connection
from django_tenants.utils import get_public_schema_name

from apps.notifications.models import Notification

logger = logging.getLogger(__name__)


def tenant_group_name(schema_name: str) -> str:
    return f"supermart_tenant_{schema_name}"


def tenant_user_group_name(schema_name: str, user_id: Any) -> str:
    return f"supermart_tenant_{schema_name}_user_{user_id}"


def platform_group_name() -> str:
    return "supermart_platform"


def platform_user_group_name(user_id: Any) -> str:
    return f"supermart_platform_user_{user_id}"


def broadcast_ws_event(group: str, event_type: str, data: dict[str, Any]) -> None:
    try:
        from channels.layers import get_channel_layer

        channel_layer = get_channel_layer()
        if channel_layer is None:
            return
        async_to_sync(channel_layer.group_send)(
            group,
            {
                "type": "realtime.event",
                "event": event_type,
                "data": data,
            },
        )
    except Exception:
        logger.debug("WebSocket broadcast skipped for group %s", group, exc_info=True)


def emit_notification(
    *,
    event_type: str,
    title: str,
    body: str = "",
    severity: str = Notification.SEVERITY_INFO,
    action_url: str = "",
    payload: dict[str, Any] | None = None,
    recipient_user_id=None,
    send_push: bool = True,
) -> Notification:
    note = Notification.objects.create(
        recipient_user_id=recipient_user_id,
        event_type=event_type,
        title=title,
        body=body,
        severity=severity,
        action_url=action_url,
        payload=payload or {},
        is_published=True,
    )
    if event_type == "inventory.low_stock":
        from shared.observability.metrics import record_stock_alert

        record_stock_alert()
    schema_name = getattr(connection, "schema_name", get_public_schema_name())
    is_public = schema_name == get_public_schema_name()
    if recipient_user_id is not None:
        group = (
            platform_user_group_name(recipient_user_id)
            if is_public
            else tenant_user_group_name(schema_name, recipient_user_id)
        )
    else:
        group = platform_group_name() if is_public else tenant_group_name(schema_name)
    event_data = {
        "id": str(note.id),
        "event_type": note.event_type,
        "title": note.title,
        "body": note.body,
        "severity": note.severity,
        "action_url": note.action_url,
        "payload": note.payload,
        "created_at": note.created_at.isoformat(),
    }
    broadcast_ws_event(group, event_type, event_data)
    if send_push:
        try:
            from apps.notifications.tasks import send_web_push_task

            send_web_push_task.delay(
                schema_name=schema_name,
                title=title,
                body=body,
                url=action_url,
                recipient_user_id=str(recipient_user_id) if recipient_user_id else None,
            )
        except Exception:
            logger.debug("Web push enqueue skipped", exc_info=True)
    return note
