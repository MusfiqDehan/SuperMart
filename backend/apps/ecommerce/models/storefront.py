from decimal import Decimal

from django.db import models

from shared.models import BaseModel


class StorefrontSettings(BaseModel):
    """Tenant-wide storefront singleton."""

    THEME_SUPERMARKET = "supermarket"
    THEME_MINIMAL = "minimal"
    THEME_BOUTIQUE = "boutique"
    THEME_MARKETPLACE = "marketplace"
    THEME_CHOICES = [
        (THEME_SUPERMARKET, "Modern Supermarket"),
        (THEME_MINIMAL, "Minimal Commerce"),
        (THEME_BOUTIQUE, "Premium Boutique"),
        (THEME_MARKETPLACE, "Grocery Marketplace"),
    ]

    enabled = models.BooleanField(default=True)
    active_theme = models.CharField(
        max_length=40, choices=THEME_CHOICES, default=THEME_SUPERMARKET
    )
    draft_config = models.JSONField(default=dict, blank=True)
    published_config = models.JSONField(default=dict, blank=True)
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

    def get_logo_asset(self):
        from shared.services.asset_attachment import AssetAttachmentService

        return AssetAttachmentService.get_primary_asset(
            parent=self, role="logo", field_name="storefront_logo"
        )

    def get_favicon_asset(self):
        from shared.services.asset_attachment import AssetAttachmentService

        return AssetAttachmentService.get_primary_asset(
            parent=self, role="thumbnail", field_name="storefront_favicon"
        )

    def get_social_cover_asset(self):
        from shared.services.asset_attachment import AssetAttachmentService

        return AssetAttachmentService.get_primary_asset(
            parent=self, role="cover", field_name="storefront_social_cover"
        )

    def __str__(self) -> str:
        return "Storefront settings"


class StorefrontPage(BaseModel):
    """Tenant-authored storefront CMS pages (/pages/<slug>)."""

    title = models.CharField(max_length=180)
    slug = models.SlugField(max_length=180, unique=True)
    content = models.TextField(blank=True, default="")
    meta_title = models.CharField(max_length=180, blank=True, default="")
    meta_description = models.CharField(max_length=320, blank=True, default="")
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "title"]

    def __str__(self) -> str:
        return self.title


class StorefrontNavigation(BaseModel):
    """Tenant header and footer navigation menus."""

    LOCATION_HEADER = "header"
    LOCATION_FOOTER = "footer"
    LOCATION_CHOICES = [
        (LOCATION_HEADER, "Header"),
        (LOCATION_FOOTER, "Footer"),
    ]

    location = models.CharField(
        max_length=20, choices=LOCATION_CHOICES, unique=True
    )
    items = models.JSONField(default=list, blank=True)

    def __str__(self) -> str:
        return self.location


class ShippingMethod(BaseModel):
    """Storefront delivery and in-store pickup options."""

    TYPE_STANDARD = "standard"
    TYPE_EXPRESS = "express"
    TYPE_PICKUP = "pickup"
    TYPE_CHOICES = [
        (TYPE_STANDARD, "Standard Delivery"),
        (TYPE_EXPRESS, "Express Delivery"),
        (TYPE_PICKUP, "In-Store Pickup"),
    ]

    name = models.CharField(max_length=120)
    code = models.SlugField(max_length=60, unique=True)
    method_type = models.CharField(
        max_length=20, choices=TYPE_CHOICES, default=TYPE_STANDARD
    )
    description = models.CharField(max_length=255, blank=True, default="")
    price = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    free_above = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    estimated_days = models.CharField(max_length=60, blank=True, default="")
    branch = models.ForeignKey(
        "branch.Branch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="shipping_methods",
    )
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self) -> str:
        return self.name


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
