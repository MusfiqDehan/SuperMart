from decimal import Decimal

from django.db import models

from apps.tenancy.theme_colors import (
    DEFAULT_PRIMARY_COLOR,
    DEFAULT_SECONDARY_COLOR,
    hex_color_validator,
)
from shared.models import UUIDPrimaryKeyMixin


class PlatformSettings(UUIDPrimaryKeyMixin, models.Model):
    """Platform-wide singleton configuration (pk managed explicitly as first row)."""

    default_timezone = models.CharField(
        max_length=50,
        default="Asia/Dhaka",
        help_text="Default IANA timezone for tenants without their own setting.",
    )
    default_language = models.CharField(
        max_length=10,
        default="en",
        help_text="Default ISO 639-1 language code.",
    )
    default_currency = models.CharField(
        max_length=10,
        default="USD",
        help_text="Default currency code.",
    )
    enable_currency_conversion = models.BooleanField(
        default=False,
        help_text="When True, converts gateway payment amounts using configured exchange rates.",
    )
    usd_to_bdt_rate = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=Decimal("120.0000"),
        help_text="Conversion rate from USD to BDT.",
    )
    exchange_rates = models.JSONField(
        default=dict,
        blank=True,
        help_text="Optional custom FX rates keyed as 'FROM_TO' -> numeric rate.",
    )
    enable_custom_domains = models.BooleanField(
        default=False,
        help_text="Global master switch for tenant custom domains.",
    )
    primary_color = models.CharField(
        max_length=7,
        default=DEFAULT_PRIMARY_COLOR,
        validators=[hex_color_validator],
        help_text="Platform accent color as #RRGGBB.",
    )
    secondary_color = models.CharField(
        max_length=7,
        default=DEFAULT_SECONDARY_COLOR,
        validators=[hex_color_validator],
        help_text="Platform supporting color as #RRGGBB.",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Platform Settings"
        verbose_name_plural = "Platform Settings"

    def __str__(self) -> str:
        return f"Platform Settings (tz={self.default_timezone}, lang={self.default_language})"

    def get_favicon_asset(self):
        from shared.services.asset_attachment import AssetAttachmentService

        return AssetAttachmentService.get_primary_asset(
            parent=self, role="thumbnail", field_name="platform_favicon"
        )

    def get_social_cover_asset(self):
        from shared.services.asset_attachment import AssetAttachmentService

        return AssetAttachmentService.get_primary_asset(
            parent=self, role="cover", field_name="platform_social_cover"
        )

    @classmethod
    def get_solo(cls):
        obj = cls.objects.first()
        if obj is None:
            obj = cls.objects.create()
        return obj
