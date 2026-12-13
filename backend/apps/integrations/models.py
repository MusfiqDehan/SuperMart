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
