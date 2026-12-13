from __future__ import annotations

from celery import shared_task
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.utils import timezone

from apps.tenancy.models import EmailQueue


@shared_task(
    bind=True,
    max_retries=3,
    name="apps.tenancy.tasks.process_email_queue_task",
)
def process_email_queue_task(self, batch_size: int = 200) -> dict:
    # Phase 1: claim a short-lived lock only to fetch the batch, then release it.
    # SMTP sends happen OUTSIDE the transaction so row locks are never held
    # across network I/O (previously a slow SMTP server held locks for minutes
    # and a soft-time-limit kill rolled back status updates for mail that had
    # already gone out, causing duplicate sends).
    with transaction.atomic():
        pending_ids = list(
            EmailQueue.objects.select_for_update(skip_locked=True)
            .filter(status=EmailQueue.STATUS_PENDING)
            .order_by("created_at")
            .values_list("id", flat=True)[:batch_size]
        )

    if not pending_ids:
        return {"sent": 0, "failed": 0}

    sent_count = 0
    failed_count = 0

    from apps.integrations.services.gmail_smtp import resolve_smtp_for_email_item

    for item in (
        EmailQueue.objects.select_related("tenant")
        .filter(id__in=pending_ids)
        .order_by("created_at")
    ):
        conn, from_email, reply_to = resolve_smtp_for_email_item(item.tenant)
        email = EmailMultiAlternatives(
            subject=item.subject,
            body=item.text_body,
            from_email=from_email,
            to=[item.to_email],
            reply_to=reply_to or None,
            connection=conn,
        )
        if item.html_body:
            email.attach_alternative(item.html_body, "text/html")

        error: str | None = None
        try:
            email.send(fail_silently=False)
        except Exception as exc:
            error = str(exc)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass

        # Phase 2: persist the per-item outcome in its own short transaction.
        with transaction.atomic():
            item.refresh_from_db(fields=["status"])
            if item.status != EmailQueue.STATUS_PENDING:
                # Another worker claimed it between fetch and update.
                continue
            item.attempts += 1
            if error is None:
                item.status = EmailQueue.STATUS_SENT
                item.sent_at = timezone.now()
                item.last_error = ""
                item.save(
                    update_fields=["status", "sent_at", "attempts", "last_error"]
                )
                sent_count += 1
            else:
                item.last_error = error
                if item.attempts >= 3:
                    item.status = EmailQueue.STATUS_FAILED
                    item.save(update_fields=["status", "attempts", "last_error"])
                else:
                    # Release back to pending immediately; the beat schedule will
                    # retry on the next tick and attempts already counts the try.
                    item.save(update_fields=["attempts", "last_error"])
                failed_count += 1

    return {"sent": sent_count, "failed": failed_count}
