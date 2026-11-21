from __future__ import annotations

from django.db import models

from apps.branch.models import Branch
from apps.configuration.constants import (
    FORMATTER_CHOICES,
    FORMATTER_JSON,
    OUTPUT_CHANNEL_CHOICES,
    OUTPUT_DIGITAL,
    PAPER_PROFILE_CHOICES,
    PAPER_THERMAL_80MM,
)
from shared.models import BaseModel


class POSCheckoutReceiptConfig(BaseModel):
    """Tenant-wide checkout receipt field configuration singleton."""

    enabled_fields = models.JSONField(default=dict, blank=True)
    return_policy_text = models.TextField(blank=True, default="")
    header_text = models.TextField(blank=True, default="")
    footer_text = models.TextField(blank=True, default="")
    default_output_channel = models.CharField(
        max_length=20,
        choices=OUTPUT_CHANNEL_CHOICES,
        default=OUTPUT_DIGITAL,
    )
    default_formatter = models.CharField(
        max_length=20,
        choices=FORMATTER_CHOICES,
        default=FORMATTER_JSON,
    )
    enabled_outputs = models.JSONField(default=dict, blank=True)
    paper_profile = models.CharField(
        max_length=20,
        choices=PAPER_PROFILE_CHOICES,
        default=PAPER_THERMAL_80MM,
    )
    printer_settings = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = "POS checkout receipt configuration"
        verbose_name_plural = "POS checkout receipt configuration"

    def __str__(self) -> str:
        return "POS checkout receipt configuration"


class POSCheckoutReceiptBranchConfig(BaseModel):
    """Per-branch receipt config override. Set fields override the base singleton."""

    branch = models.ForeignKey(
        Branch,
        on_delete=models.CASCADE,
        related_name="checkout_receipt_configs",
    )
    enabled_fields = models.JSONField(null=True, blank=True)
    return_policy_text = models.TextField(null=True, blank=True)
    header_text = models.TextField(null=True, blank=True)
    footer_text = models.TextField(null=True, blank=True)
    default_output_channel = models.CharField(
        max_length=20,
        choices=OUTPUT_CHANNEL_CHOICES,
        null=True,
        blank=True,
    )
    default_formatter = models.CharField(
        max_length=20,
        choices=FORMATTER_CHOICES,
        null=True,
        blank=True,
    )
    enabled_outputs = models.JSONField(null=True, blank=True)
    paper_profile = models.CharField(
        max_length=20,
        choices=PAPER_PROFILE_CHOICES,
        null=True,
        blank=True,
    )
    printer_settings = models.JSONField(null=True, blank=True)

    class Meta:
        verbose_name = "POS checkout receipt branch configuration"
        verbose_name_plural = "POS checkout receipt branch configurations"
        constraints = [
            models.UniqueConstraint(
                fields=["branch"],
                name="uniq_pos_checkout_receipt_branch_config",
            ),
        ]

    def __str__(self) -> str:
        return f"Receipt config override for {self.branch}"


class POSReceiptPrinterDevice(BaseModel):
    """Branch-registered printer/output device for multi-device receipt rendering."""

    branch = models.ForeignKey(
        Branch,
        on_delete=models.CASCADE,
        related_name="receipt_printer_devices",
    )
    name = models.CharField(max_length=120)
    device_key = models.CharField(max_length=50)
    output_channel = models.CharField(max_length=20, choices=OUTPUT_CHANNEL_CHOICES)
    formatter = models.CharField(max_length=20, choices=FORMATTER_CHOICES)
    paper_profile = models.CharField(
        max_length=20,
        choices=PAPER_PROFILE_CHOICES,
        default=PAPER_THERMAL_80MM,
    )
    settings = models.JSONField(default=dict, blank=True)
    connection_config = models.JSONField(default=dict, blank=True)
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["branch", "device_key"],
                name="uniq_receipt_printer_device_key_branch",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.device_key} @ {self.branch})"
