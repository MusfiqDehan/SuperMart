from django.db import models

from shared.models import BaseModel


class Notification(BaseModel):
    """Schema-isolated persistent notifications (public = platform, tenant = store)."""

    SEVERITY_INFO = "info"
    SEVERITY_SUCCESS = "success"
    SEVERITY_WARNING = "warning"
    SEVERITY_ERROR = "error"
    SEVERITY_CHOICES = [
        (SEVERITY_INFO, "Info"),
        (SEVERITY_SUCCESS, "Success"),
        (SEVERITY_WARNING, "Warning"),
        (SEVERITY_ERROR, "Error"),
    ]

    recipient_user_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="NULL means broadcast to all authenticated staff in this schema.",
    )
    event_type = models.CharField(max_length=80, db_index=True)
    title = models.CharField(max_length=180)
    body = models.TextField(blank=True, default="")
    severity = models.CharField(
        max_length=20, choices=SEVERITY_CHOICES, default=SEVERITY_INFO
    )
    action_url = models.CharField(max_length=300, blank=True, default="")
    payload = models.JSONField(default=dict, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["recipient_user_id", "is_read", "-created_at"],
                name="idx_notif_recip_read_dt",
            ),
        ]

    def __str__(self) -> str:
        return f"[{self.event_type}] {self.title}"


class PushSubscription(BaseModel):
    """Web Push API subscriptions scoped per schema & actor."""

    ACTOR_STAFF = "staff"
    ACTOR_PLATFORM = "platform"
    ACTOR_CUSTOMER = "customer"
    ACTOR_CHOICES = [
        (ACTOR_STAFF, "Tenant Staff"),
        (ACTOR_PLATFORM, "Platform Operator"),
        (ACTOR_CUSTOMER, "Storefront Customer"),
    ]

    actor_type = models.CharField(
        max_length=20, choices=ACTOR_CHOICES, default=ACTOR_STAFF
    )
    actor_id = models.UUIDField(null=True, blank=True, db_index=True)
    endpoint = models.TextField(unique=True)
    p256dh = models.CharField(max_length=255)
    auth = models.CharField(max_length=255)
    user_agent = models.CharField(max_length=300, blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["is_active", "actor_type", "actor_id"],
                name="idx_push_active_actor",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.actor_type}:{self.actor_id} ({self.endpoint[:40]})"
