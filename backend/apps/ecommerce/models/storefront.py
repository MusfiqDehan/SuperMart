from decimal import Decimal

from django.db import models

from shared.models import BaseModel


class StorefrontSettings(BaseModel):
    """Tenant-wide storefront singleton."""

    enabled = models.BooleanField(default=True)
    guest_checkout_enabled = models.BooleanField(default=True)
    accounts_enabled = models.BooleanField(default=True)
    reviews_enabled = models.BooleanField(default=True)
    cod_enabled = models.BooleanField(default=True)
    sslcommerz_enabled = models.BooleanField(default=True)
    flat_delivery_fee = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0")
    )
    reservation_timeout_minutes = models.PositiveIntegerField(default=30)
    default_branch = models.ForeignKey(
        "branch.Branch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="default_storefronts",
    )
    announcement = models.CharField(max_length=240, blank=True, default="")
    commerce_cta_label = models.CharField(max_length=80, blank=True, default="Shop now")
    commerce_cta_url = models.CharField(max_length=255, blank=True, default="/store")
    section_visibility = models.JSONField(default=dict, blank=True)
    section_order = models.JSONField(default=list, blank=True)
    featured_category_ids = models.JSONField(default=list, blank=True)
    featured_product_ids = models.JSONField(default=list, blank=True)

    class Meta:
        verbose_name = "Storefront settings"

    def __str__(self) -> str:
        return "Storefront settings"


class StorefrontBranch(BaseModel):
    branch = models.OneToOneField(
        "branch.Branch",
        on_delete=models.CASCADE,
        related_name="storefront_profile",
    )
    fulfills_online_orders = models.BooleanField(default=True)
    pickup_enabled = models.BooleanField(default=False)

    def __str__(self) -> str:
        return str(self.branch_id)
