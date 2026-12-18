"""Celery background tasks for Meta scheduled social posts, WhatsApp broadcasts & order alerts."""

from __future__ import annotations

import logging

from celery import shared_task
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, schema_context

logger = logging.getLogger(__name__)


@shared_task(
    name="apps.integrations.tasks.dispatch_due_meta_scheduled_posts",
    soft_time_limit=50,
    time_limit=60,
)
def dispatch_due_meta_scheduled_posts() -> dict[str, int]:
    """Every 60s, publish due local scheduled posts across all active tenants."""
    from django.core.cache import cache
    from apps.integrations.models import MetaSocialPost
    from apps.integrations.services.meta.inbox_and_webhooks import (
        publish_scheduled_post_now,
    )
    from apps.tenancy.models import Tenant

    # Prevent overlapping 60s Beat runs from double-publishing the same posts.
    lock_key = "supermart:lock:meta_scheduled_posts_sweep"
    if not cache.add(lock_key, "1", timeout=55):
        return {"published": 0, "failed": 0, "synced_native": 0, "skipped_locked": 1}

    now = timezone.now()
    published = 0
    failed = 0
    synced_native = 0

    try:
        with schema_context(get_public_schema_name()):
            tenants = list(
                Tenant.objects.filter(is_enabled=True, is_read_only=False)
                .exclude(schema_name="public")
            )

        for tenant in tenants:
            try:
                with schema_context(tenant.schema_name):
                    due_local = list(
                        MetaSocialPost.objects.filter(
                            status=MetaSocialPost.STATUS_SCHEDULED_LOCAL,
                            scheduled_for__lte=now,
                        )[:20]
                    )
                    synced_native += MetaSocialPost.objects.filter(
                        status=MetaSocialPost.STATUS_SCHEDULED_NATIVE,
                        scheduled_for__lte=now,
                    ).update(status=MetaSocialPost.STATUS_PUBLISHED, published_at=now)
                for post in due_local:
                    try:
                        publish_scheduled_post_now(tenant=tenant, post=post)
                        published += 1
                    except Exception:
                        failed += 1
            except Exception:
                logger.debug(
                    "Skipping Meta scheduled post sweep for schema %s",
                    tenant.schema_name,
                    exc_info=True,
                )
    finally:
        cache.delete(lock_key)

    return {"published": published, "failed": failed, "synced_native": synced_native}


@shared_task(
    name="apps.integrations.tasks.dispatch_whatsapp_broadcast_campaign",
    soft_time_limit=240,
    time_limit=300,
)
def dispatch_whatsapp_broadcast_campaign(schema_name: str, campaign_id: str) -> dict:
    from apps.integrations.services.meta.whatsapp import (
        execute_whatsapp_broadcast_campaign,
    )
    from apps.tenancy.models import Tenant

    with schema_context(get_public_schema_name()):
        tenant = Tenant.objects.filter(schema_name=schema_name).first()
    if tenant is None:
        return {"ok": False, "reason": "tenant_not_found"}
    campaign = execute_whatsapp_broadcast_campaign(
        tenant=tenant, campaign_id=campaign_id
    )
    return {
        "ok": True,
        "campaign_id": str(campaign.id),
        "sent": campaign.sent_count,
        "failed": campaign.failed_count,
    }


@shared_task(
    name="apps.integrations.tasks.send_whatsapp_order_notification_task",
    soft_time_limit=25,
    time_limit=35,
)
def send_whatsapp_order_notification_task(
    *,
    schema_name: str,
    event_kind: str,
    customer_phone: str,
    order_number: str,
    customer_name: str = "",
    total_display: str = "",
    courier_name: str = "",
    tracking_code: str = "",
) -> bool:
    from apps.integrations.services.meta.whatsapp import send_whatsapp_order_alert
    from apps.tenancy.models import Tenant

    with schema_context(get_public_schema_name()):
        tenant = Tenant.objects.filter(schema_name=schema_name).first()
    if tenant is None:
        return False
    return send_whatsapp_order_alert(
        tenant=tenant,
        event_kind=event_kind,
        customer_phone=customer_phone,
        order_number=order_number,
        customer_name=customer_name,
        total_display=total_display,
        courier_name=courier_name,
        tracking_code=tracking_code,
    )
