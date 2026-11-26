from __future__ import annotations

from django.db import models

from apps.branch.models import Branch
from shared.models import BaseModel


class PaymentMethod(BaseModel):
    """Tenant-configurable POS payment method.

    A NULL ``branch`` means the method is tenant-global (visible to every
    branch); a non-null ``branch`` means a branch-specific method. Uniqueness
    is enforced on ``(code, branch)`` so a branch can override a global method
    of the same code with its own configuration.
    """

    code = models.CharField(max_length=50)
    label = models.CharField(max_length=120)
    icon = models.CharField(max_length=255, blank=True, default="")
    color = models.CharField(max_length=32, blank=True, default="")
    modal_target = models.CharField(max_length=120, blank=True, default="")
    width = models.CharField(max_length=20, blank=True, default="")
    gateway_slug = models.CharField(
        max_length=50,
        blank=True,
        default="",
        help_text="Links to a billing PaymentGateway slug for online methods.",
    )
    config_schema = models.JSONField(default=dict, blank=True)
    config = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.IntegerField(default=0)
    branch = models.ForeignKey(
        Branch,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="payment_methods",
    )

    class Meta:
        ordering = ["sort_order", "label"]
        constraints = [
            models.UniqueConstraint(
                fields=["code", "branch"],
                name="uniq_payment_method_code_branch",
            ),
            models.UniqueConstraint(
                fields=["code"],
                condition=models.Q(branch__isnull=True),
                name="uniq_payment_method_code_global",
            ),
        ]

    def __str__(self) -> str:
        scope = self.branch_id or "global"
        return f"{self.label} ({self.code} @ {scope})"


class POSConfig(BaseModel):
    """Tenant-wide POS settings singleton.

    Exactly one row is expected per tenant schema; the API lazily creates
    defaults on first read so the endpoint never 500s on a fresh tenant.
    """

    tax_rate = models.DecimalField(max_digits=5, decimal_places=4, default=0.12)
    tax_enabled = models.BooleanField(default=True)
    currency = models.CharField(max_length=8, default="USD")
    loyalty_enabled = models.BooleanField(default=True)
    points_per_discount_percent = models.PositiveIntegerField(default=1)
    max_loyalty_discount_percent = models.PositiveIntegerField(default=20)
    points_per_currency_unit = models.DecimalField(
        max_digits=6, decimal_places=2, default=0
    )
    min_subtotal_to_earn_points = models.DecimalField(
        max_digits=12, decimal_places=2, default=0
    )
    low_stock_threshold = models.PositiveIntegerField(default=5)
    scan_sound_enabled = models.BooleanField(
        default=True,
        help_text="Play audio feedback after barcode scans on POS.",
    )

    class Meta:
        verbose_name = "POS configuration"
        verbose_name_plural = "POS configuration"

    def __str__(self) -> str:
        return "POS configuration"


class POSBranchConfig(BaseModel):
    """Per-branch POS override. Only set (non-null) fields override the base."""

    branch = models.ForeignKey(
        Branch,
        on_delete=models.CASCADE,
        related_name="pos_configs",
    )
    tax_rate = models.DecimalField(
        max_digits=5, decimal_places=4, null=True, blank=True
    )
    tax_enabled = models.BooleanField(null=True, blank=True)
    currency = models.CharField(max_length=8, blank=True, default="")
    loyalty_enabled = models.BooleanField(null=True, blank=True)
    points_per_discount_percent = models.PositiveIntegerField(null=True, blank=True)
    max_loyalty_discount_percent = models.PositiveIntegerField(null=True, blank=True)
    points_per_currency_unit = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    min_subtotal_to_earn_points = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    low_stock_threshold = models.PositiveIntegerField(null=True, blank=True)
    scan_sound_enabled = models.BooleanField(
        null=True,
        blank=True,
        help_text="Override tenant scan sound setting for this branch.",
    )

    class Meta:
        verbose_name = "POS branch configuration"
        verbose_name_plural = "POS branch configurations"
        constraints = [
            models.UniqueConstraint(
                fields=["branch"],
                name="uniq_pos_branch_config_branch",
            ),
        ]

    def __str__(self) -> str:
        return f"POS config for {self.branch_id}"
