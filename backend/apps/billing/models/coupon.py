from decimal import Decimal

from django.db import models
from django.utils import timezone

from shared.models import BaseModel


class PlatformCoupon(BaseModel):
    """Platform-level SaaS subscription coupon (public schema)."""

    TYPE_PERCENTAGE = "percentage"
    TYPE_FIXED = "fixed"
    TYPE_CHOICES = [
        (TYPE_PERCENTAGE, "Percentage"),
        (TYPE_FIXED, "Fixed Amount"),
    ]

    code = models.CharField(max_length=50, unique=True)
    description = models.CharField(max_length=255, blank=True, default="")
    discount_type = models.CharField(
        max_length=20, choices=TYPE_CHOICES, default=TYPE_PERCENTAGE
    )
    discount_value = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    max_uses = models.PositiveIntegerField(
        default=0, help_text="0 means unlimited uses."
    )
    used_count = models.PositiveIntegerField(default=0)
    valid_from = models.DateTimeField(null=True, blank=True)
    valid_to = models.DateTimeField(null=True, blank=True)
    applicable_packages = models.JSONField(
        default=list,
        blank=True,
        help_text="Optional list of package slugs; empty means all packages.",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if self.code:
            self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def calculate_discount(self, amount: Decimal, package_slug: str = "") -> Decimal:
        now = timezone.now()
        if not self.is_active:
            raise ValueError("Coupon is inactive.")
        if self.valid_from and now < self.valid_from:
            raise ValueError("Coupon is not active yet.")
        if self.valid_to and now > self.valid_to:
            raise ValueError("Coupon has expired.")
        if self.max_uses > 0 and self.used_count >= self.max_uses:
            raise ValueError("Coupon usage limit reached.")
        if self.applicable_packages and package_slug not in self.applicable_packages:
            raise ValueError("Coupon does not apply to the selected plan.")
        if self.discount_type == self.TYPE_PERCENTAGE:
            disc = (amount * self.discount_value / Decimal("100")).quantize(
                Decimal("0.01")
            )
        else:
            disc = self.discount_value
        return min(amount, max(Decimal("0.00"), disc))

    def __str__(self) -> str:
        return self.code
