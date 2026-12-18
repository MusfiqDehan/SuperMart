import json
import logging

from celery import shared_task
from django.conf import settings
from django_tenants.utils import get_public_schema_name, schema_context

logger = logging.getLogger(__name__)


@shared_task(ignore_result=True, soft_time_limit=45, time_limit=60)
def send_web_push_task(
    *,
    schema_name: str,
    title: str,
    body: str = "",
    url: str = "/",
    recipient_user_id: str | None = None,
    actor_type: str | None = None,
) -> None:
    private_key = getattr(settings, "VAPID_PRIVATE_KEY", "") or ""
    claims_email = getattr(
        settings, "VAPID_CLAIMS_EMAIL", "mailto:admin@supermart.musfiqdehan.com"
    )
    if not private_key:
        return
    try:
        from pywebpush import WebPushException, webpush
    except ImportError:
        return

    from apps.notifications.models import PushSubscription
    from apps.notifications.views import validate_web_push_endpoint

    effective_actor_type = actor_type
    if not effective_actor_type:
        effective_actor_type = (
            PushSubscription.ACTOR_PLATFORM
            if schema_name == get_public_schema_name()
            else PushSubscription.ACTOR_STAFF
        )

    payload = json.dumps({"title": title, "body": body, "url": url})
    with schema_context(schema_name):
        qs = PushSubscription.objects.filter(
            is_active=True,
            actor_type=effective_actor_type,
        )
        if recipient_user_id:
            qs = qs.filter(actor_id=recipient_user_id)
        for sub in qs[:200]:
            if not validate_web_push_endpoint(sub.endpoint):
                sub.is_active = False
                sub.save(update_fields=["is_active", "updated_at"])
                continue
            try:
                webpush(
                    subscription_info={
                        "endpoint": sub.endpoint,
                        "keys": {"p256dh": sub.p256dh, "auth": sub.auth},
                    },
                    data=payload,
                    vapid_private_key=private_key,
                    vapid_claims={"sub": claims_email},
                    timeout=10,
                )
            except WebPushException as exc:
                status_code = getattr(getattr(exc, "response", None), "status_code", None)
                if status_code in (404, 410):
                    sub.is_active = False
                    sub.save(update_fields=["is_active", "updated_at"])
            except Exception:
                logger.warning("Web push failed for sub %s", sub.id, exc_info=True)
