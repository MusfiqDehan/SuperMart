"""Models for Platform-level and Tenant-level third-party integration configs."""

from __future__ import annotations

from django.db import models

from apps.integrations.crypto import (
    build_masked_secret_summary,
    decrypt_secrets,
    encrypt_secrets,
)
from shared.models import BaseModel


class _BaseIntegrationConfig(BaseModel):
    """Abstract base for encrypted integration configurations."""

    TEST_STATUS_SUCCESS = "success"
    TEST_STATUS_ERROR = "error"
    TEST_STATUS_CHOICES = [
        ("", "Not tested"),
        (TEST_STATUS_SUCCESS, "Success"),
        (TEST_STATUS_ERROR, "Error"),
    ]

    slug = models.CharField(max_length=50, unique=True, db_index=True)
    is_enabled = models.BooleanField(default=False)
    is_sandbox = models.BooleanField(default=True)
    public_config = models.JSONField(default=dict, blank=True)
    encrypted_secrets = models.TextField(blank=True, default="")
    last_tested_at = models.DateTimeField(null=True, blank=True)
    last_test_status = models.CharField(
        max_length=20, choices=TEST_STATUS_CHOICES, blank=True, default=""
    )
    last_test_message = models.TextField(blank=True, default="")

    class Meta:
        abstract = True
        ordering = ["slug"]

    def get_secrets(self) -> dict[str, str]:
        return decrypt_secrets(self.encrypted_secrets)

    def set_secrets(self, secrets_dict: dict[str, str]) -> None:
        self.encrypted_secrets = encrypt_secrets(secrets_dict)

    def get_masked_secrets(self) -> dict[str, str]:
        return build_masked_secret_summary(self.get_secrets())

    def get_configured_secret_keys(self) -> list[str]:
        return sorted(k for k, v in self.get_secrets().items() if v)


class PlatformIntegrationConfig(_BaseIntegrationConfig):
    """Platform-wide credentials stored in the public schema."""

    class Meta:
        ordering = ["slug"]
        verbose_name = "Platform integration configuration"

    def get_qr_image_asset(self):
        from shared.services.asset_attachment import AssetAttachmentService

        return AssetAttachmentService.get_primary_asset(
            parent=self, role="thumbnail", field_name="bkash_personal_qr"
        )

    def __str__(self) -> str:
        return f"platform:{self.slug} ({'on' if self.is_enabled else 'off'})"


class TenantIntegrationConfig(_BaseIntegrationConfig):
    """Tenant-scoped credentials stored strictly inside each tenant schema."""

    class Meta:
        ordering = ["slug"]
        verbose_name = "Tenant integration configuration"

    def get_qr_image_asset(self):
        from shared.services.asset_attachment import AssetAttachmentService

        return AssetAttachmentService.get_primary_asset(
            parent=self, role="thumbnail", field_name="bkash_personal_qr"
        )

    def __str__(self) -> str:
        return f"tenant:{self.slug} ({'on' if self.is_enabled else 'off'})"


class MetaChannelRoute(BaseModel):
    """Public-schema routing index mapping external Meta IDs to the owning tenant."""

    CHANNEL_FACEBOOK_PAGE = "facebook_page"
    CHANNEL_INSTAGRAM = "instagram"
    CHANNEL_THREADS = "threads"
    CHANNEL_WHATSAPP = "whatsapp"
    CHANNEL_CHOICES = [
        (CHANNEL_FACEBOOK_PAGE, "Facebook Page"),
        (CHANNEL_INSTAGRAM, "Instagram Business"),
        (CHANNEL_THREADS, "Threads"),
        (CHANNEL_WHATSAPP, "WhatsApp Business"),
    ]

    channel = models.CharField(max_length=32, choices=CHANNEL_CHOICES, db_index=True)
    external_id = models.CharField(max_length=128, db_index=True)
    waba_id = models.CharField(max_length=128, blank=True, default="", db_index=True)
    tenant = models.ForeignKey(
        "tenancy.Tenant",
        on_delete=models.CASCADE,
        related_name="meta_channel_routes",
    )
    display_name = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["channel", "external_id"],
                name="uniq_meta_channel_route",
            )
        ]

    def __str__(self) -> str:
        return f"{self.channel}:{self.external_id} -> {self.tenant_id}"


class MetaSocialPost(BaseModel):
    """Cross-channel social posts, drafts, and hybrid-scheduled items (FB/IG/Threads)."""

    CHANNEL_FACEBOOK_PAGE = "facebook_page"
    CHANNEL_INSTAGRAM = "instagram"
    CHANNEL_THREADS = "threads"
    CHANNEL_CHOICES = [
        (CHANNEL_FACEBOOK_PAGE, "Facebook Page"),
        (CHANNEL_INSTAGRAM, "Instagram"),
        (CHANNEL_THREADS, "Threads"),
    ]

    MEDIA_TEXT = "text"
    MEDIA_IMAGE = "image"
    MEDIA_CAROUSEL = "carousel"
    MEDIA_REEL = "reel"
    MEDIA_LINK = "link"
    MEDIA_TYPE_CHOICES = [
        (MEDIA_TEXT, "Text"),
        (MEDIA_IMAGE, "Image"),
        (MEDIA_CAROUSEL, "Carousel"),
        (MEDIA_REEL, "Reel"),
        (MEDIA_LINK, "Link"),
    ]

    STATUS_DRAFT = "draft"
    STATUS_SCHEDULED_NATIVE = "scheduled_native"
    STATUS_SCHEDULED_LOCAL = "scheduled_local"
    STATUS_PUBLISHED = "published"
    STATUS_FAILED = "failed"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_SCHEDULED_NATIVE, "Scheduled (Meta Native)"),
        (STATUS_SCHEDULED_LOCAL, "Scheduled (SuperMart Cloud)"),
        (STATUS_PUBLISHED, "Published"),
        (STATUS_FAILED, "Failed"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    batch_id = models.UUIDField(null=True, blank=True, db_index=True)
    channel = models.CharField(max_length=32, choices=CHANNEL_CHOICES, db_index=True)
    media_type = models.CharField(
        max_length=20, choices=MEDIA_TYPE_CHOICES, default=MEDIA_TEXT
    )
    status = models.CharField(
        max_length=24, choices=STATUS_CHOICES, default=STATUS_DRAFT, db_index=True
    )
    message = models.TextField(blank=True, default="")
    link_url = models.URLField(max_length=500, blank=True, default="")
    media_urls = models.JSONField(default=list, blank=True)
    product_id = models.UUIDField(null=True, blank=True)
    scheduled_for = models.DateTimeField(null=True, blank=True, db_index=True)
    external_post_id = models.CharField(max_length=128, blank=True, default="", db_index=True)
    permalink_url = models.URLField(max_length=500, blank=True, default="")
    published_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(
        "tenancy.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="meta_social_posts",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["status", "scheduled_for"],
                name="idx_meta_post_status_sched",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.channel}:{self.status}:{self.id}"


class MetaConversationThread(BaseModel):
    """Unified omnichannel conversation thread (Messenger, IG DM, WhatsApp)."""

    CHANNEL_MESSENGER = "facebook_messenger"
    CHANNEL_INSTAGRAM_DM = "instagram_dm"
    CHANNEL_WHATSAPP = "whatsapp"
    CHANNEL_CHOICES = [
        (CHANNEL_MESSENGER, "Facebook Messenger"),
        (CHANNEL_INSTAGRAM_DM, "Instagram DM"),
        (CHANNEL_WHATSAPP, "WhatsApp"),
    ]

    STATUS_OPEN = "open"
    STATUS_RESOLVED = "resolved"
    STATUS_CHOICES = [
        (STATUS_OPEN, "Open"),
        (STATUS_RESOLVED, "Resolved"),
    ]

    channel = models.CharField(max_length=32, choices=CHANNEL_CHOICES, db_index=True)
    external_user_id = models.CharField(max_length=128, db_index=True)
    sender_name = models.CharField(max_length=255, blank=True, default="")
    sender_handle = models.CharField(max_length=128, blank=True, default="")
    sender_avatar = models.URLField(max_length=500, blank=True, default="")
    last_message_preview = models.CharField(max_length=500, blank=True, default="")
    last_message_at = models.DateTimeField(null=True, blank=True, db_index=True)
    unread_count = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_OPEN, db_index=True
    )
    welcomed_at = models.DateTimeField(null=True, blank=True)
    customer_id = models.UUIDField(null=True, blank=True, db_index=True)

    class Meta:
        ordering = ["-last_message_at", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["channel", "external_user_id"],
                name="uniq_meta_thread_channel_user",
            )
        ]

    def __str__(self) -> str:
        return f"{self.channel}:{self.sender_name or self.external_user_id}"


class MetaMessage(BaseModel):
    """Individual message inside a MetaConversationThread."""

    DIR_INBOUND = "inbound"
    DIR_OUTBOUND = "outbound"
    DIR_AUTO_REPLY = "auto_reply"
    DIR_TEMPLATE = "template"
    DIRECTION_CHOICES = [
        (DIR_INBOUND, "Inbound"),
        (DIR_OUTBOUND, "Outbound"),
        (DIR_AUTO_REPLY, "Auto Reply"),
        (DIR_TEMPLATE, "Template"),
    ]

    TYPE_TEXT = "text"
    TYPE_IMAGE = "image"
    TYPE_TEMPLATE = "template"
    TYPE_INTERACTIVE = "interactive"
    TYPE_AUDIO = "audio"
    TYPE_DOCUMENT = "document"
    TYPE_CHOICES = [
        (TYPE_TEXT, "Text"),
        (TYPE_IMAGE, "Image"),
        (TYPE_TEMPLATE, "Template"),
        (TYPE_INTERACTIVE, "Interactive"),
        (TYPE_AUDIO, "Audio"),
        (TYPE_DOCUMENT, "Document"),
    ]

    DELIVERY_SENT = "sent"
    DELIVERY_DELIVERED = "delivered"
    DELIVERY_READ = "read"
    DELIVERY_FAILED = "failed"
    DELIVERY_RECEIVED = "received"
    DELIVERY_CHOICES = [
        (DELIVERY_SENT, "Sent"),
        (DELIVERY_DELIVERED, "Delivered"),
        (DELIVERY_READ, "Read"),
        (DELIVERY_FAILED, "Failed"),
        (DELIVERY_RECEIVED, "Received"),
    ]

    thread = models.ForeignKey(
        MetaConversationThread,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    external_mid = models.CharField(max_length=191, blank=True, default="", db_index=True)
    direction = models.CharField(max_length=20, choices=DIRECTION_CHOICES)
    message_type = models.CharField(
        max_length=20, choices=TYPE_CHOICES, default=TYPE_TEXT
    )
    text = models.TextField(blank=True, default="")
    attachments = models.JSONField(default=list, blank=True)
    delivery_status = models.CharField(
        max_length=20, choices=DELIVERY_CHOICES, default=DELIVERY_SENT
    )
    sent_by = models.ForeignKey(
        "tenancy.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="sent_meta_messages",
    )
    sent_at = models.DateTimeField(db_index=True)

    class Meta:
        ordering = ["sent_at", "created_at"]
        indexes = [
            models.Index(
                fields=["thread", "sent_at"],
                name="idx_meta_msg_thread_sent",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.direction}:{self.text[:30]}"


class MetaAutoReplyRule(BaseModel):
    """Omnichannel automated reply rule (Welcome, Keyword, Away) for Messenger, IG DM & WhatsApp."""

    RULE_WELCOME = "welcome"
    RULE_KEYWORD = "keyword"
    RULE_AWAY = "away"
    RULE_TYPE_CHOICES = [
        (RULE_WELCOME, "Welcome Greeting"),
        (RULE_KEYWORD, "Keyword Trigger"),
        (RULE_AWAY, "Away / Off-Hours"),
    ]

    MATCH_CONTAINS = "contains"
    MATCH_EXACT = "exact"
    MATCH_MODE_CHOICES = [
        (MATCH_CONTAINS, "Contains keyword"),
        (MATCH_EXACT, "Exact match"),
    ]

    channels = models.JSONField(default=list, blank=True)
    rule_type = models.CharField(max_length=20, choices=RULE_TYPE_CHOICES, db_index=True)
    name = models.CharField(max_length=120)
    is_active = models.BooleanField(default=True)
    keywords = models.JSONField(default=list, blank=True)
    match_mode = models.CharField(
        max_length=16, choices=MATCH_MODE_CHOICES, default=MATCH_CONTAINS
    )
    reply_text = models.TextField()
    linked_product_id = models.UUIDField(null=True, blank=True)
    schedule_start_time = models.TimeField(null=True, blank=True)
    schedule_end_time = models.TimeField(null=True, blank=True)
    priority = models.PositiveIntegerField(default=10)
    trigger_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["priority", "-created_at"]

    def __str__(self) -> str:
        return f"{self.rule_type}:{self.name}"


class WhatsAppTemplate(BaseModel):
    """Synced Meta WhatsApp Business Message Templates."""

    CAT_UTILITY = "UTILITY"
    CAT_MARKETING = "MARKETING"
    CAT_AUTH = "AUTHENTICATION"
    CATEGORY_CHOICES = [
        (CAT_UTILITY, "Utility"),
        (CAT_MARKETING, "Marketing"),
        (CAT_AUTH, "Authentication"),
    ]

    STATUS_APPROVED = "APPROVED"
    STATUS_PENDING = "PENDING"
    STATUS_REJECTED = "REJECTED"
    STATUS_CHOICES = [
        (STATUS_APPROVED, "Approved"),
        (STATUS_PENDING, "Pending"),
        (STATUS_REJECTED, "Rejected"),
    ]

    external_template_id = models.CharField(max_length=128, blank=True, default="", db_index=True)
    name = models.CharField(max_length=160, db_index=True)
    language = models.CharField(max_length=20, default="en_US")
    category = models.CharField(max_length=32, choices=CATEGORY_CHOICES, default=CAT_UTILITY)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default=STATUS_PENDING)
    components = models.JSONField(default=list, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["name", "language"]
        constraints = [
            models.UniqueConstraint(
                fields=["name", "language"],
                name="uniq_whatsapp_template_name_lang",
            )
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.language}) [{self.status}]"


class WhatsAppBroadcastCampaign(BaseModel):
    """Targeted WhatsApp Business Template broadcast campaign."""

    STATUS_DRAFT = "draft"
    STATUS_SCHEDULED = "scheduled"
    STATUS_SENDING = "sending"
    STATUS_COMPLETED = "completed"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_SCHEDULED, "Scheduled"),
        (STATUS_SENDING, "Sending"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_FAILED, "Failed"),
    ]

    name = models.CharField(max_length=160)
    template = models.ForeignKey(
        WhatsAppTemplate,
        on_delete=models.PROTECT,
        related_name="campaigns",
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT, db_index=True
    )
    target_filter = models.JSONField(default=dict, blank=True)
    body_variables = models.JSONField(default=list, blank=True)
    scheduled_for = models.DateTimeField(null=True, blank=True)
    total_recipients = models.PositiveIntegerField(default=0)
    sent_count = models.PositiveIntegerField(default=0)
    failed_count = models.PositiveIntegerField(default=0)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        "tenancy.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="whatsapp_campaigns",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.name} [{self.status}]"
