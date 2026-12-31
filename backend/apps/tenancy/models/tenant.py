from django.db import models
from django_tenants.models import DomainMixin, TenantMixin

from apps.tenancy.theme_colors import (
    DEFAULT_PRIMARY_COLOR,
    DEFAULT_SECONDARY_COLOR,
    hex_color_validator,
)
from shared.models import UUIDPrimaryKeyMixin


class Tenant(UUIDPrimaryKeyMixin, TenantMixin):
    ENTRY_ALLOWED_STATUSES = {"active", "trial"}

    name = models.CharField(max_length=255)
    slug = models.SlugField(unique=True)
    code = models.CharField(max_length=50, unique=True)

    timezone = models.CharField(max_length=50, default="Asia/Dhaka")
    currency = models.CharField(max_length=10, default="USD")
    locale = models.CharField(max_length=10, default="en")

    plan = models.CharField(max_length=50, default="free")
    billing_email = models.EmailField(blank=True)
    subscription_start = models.DateTimeField(null=True, blank=True)
    subscription_end = models.DateTimeField(null=True, blank=True)

    is_trial = models.BooleanField(default=True)
    trial_ends_at = models.DateTimeField(null=True, blank=True)

    status = models.CharField(
        max_length=20,
        choices=[
            ("active", "Active"),
            ("suspended", "Suspended"),
            ("cancelled", "Cancelled"),
            ("trial", "Trial"),
        ],
        default="trial",
    )

    max_users = models.IntegerField(default=10)
    max_branches = models.IntegerField(default=1)
    max_roles = models.IntegerField(
        default=5,
        help_text="Maximum custom roles this tenant can create.",
    )
    max_staff_per_branch = models.IntegerField(
        default=0,
        help_text="Maximum staff per branch. 0 means unlimited.",
    )
    is_enabled = models.BooleanField(default=True)
    is_read_only = models.BooleanField(
        default=False,
        help_text="When True, tenant can only read data; all create/update/patch/delete operations are blocked.",
    )

    custom_domain_enabled = models.BooleanField(
        default=False,
        help_text="When True, this tenant may connect a custom domain from Settings.",
    )
    landing_page_enabled = models.BooleanField(default=True)
    primary_color = models.CharField(
        max_length=7,
        default=DEFAULT_PRIMARY_COLOR,
        validators=[hex_color_validator],
        help_text="Tenant accent color as #RRGGBB. Drives buttons, links, and POS highlights.",
    )
    secondary_color = models.CharField(
        max_length=7,
        default=DEFAULT_SECONDARY_COLOR,
        validators=[hex_color_validator],
        help_text="Tenant supporting color as #RRGGBB. Drives text, surfaces, and dark-theme mix.",
    )
    uses_platform_branding = models.BooleanField(
        default=True,
        help_text="When True, tenant dynamically inherits PlatformSettings primary/secondary colors.",
    )
    features = models.JSONField(default=dict, blank=True)
    app_releases = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Published native desktop/mobile installer URLs per surface "
            "(storefront, workspace) and OS."
        ),
    )
    owner_email = models.EmailField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        "tenancy.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_tenants",
    )
    updated_by = models.ForeignKey(
        "tenancy.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_tenants",
    )

    auto_create_schema = True

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def allows_user_entry(self) -> bool:
        return self.is_enabled and self.status in self.ENTRY_ALLOWED_STATUSES

    def get_effective_brand_colors(self) -> tuple[str, str]:
        """Return (primary_color, secondary_color), inheriting PlatformSettings when not overridden."""
        if self.uses_platform_branding:
            from django_tenants.utils import get_public_schema_name, schema_context
            from apps.tenancy.models.platform_settings import PlatformSettings

            with schema_context(get_public_schema_name()):
                ps = PlatformSettings.objects.only("primary_color", "secondary_color").first()
            if ps is not None:
                return (
                    ps.primary_color or DEFAULT_PRIMARY_COLOR,
                    ps.secondary_color or DEFAULT_SECONDARY_COLOR,
                )
            return DEFAULT_PRIMARY_COLOR, DEFAULT_SECONDARY_COLOR
        return (
            self.primary_color or DEFAULT_PRIMARY_COLOR,
            self.secondary_color or DEFAULT_SECONDARY_COLOR,
        )

    def get_company_logo_asset(self):
        from shared.services.asset_attachment import (
            AssetAttachmentService,
            TENANT_COMPANY_LOGO_FIELD,
            TENANT_COMPANY_LOGO_ROLE,
        )

        return AssetAttachmentService.get_primary_asset(
            parent=self,
            role=TENANT_COMPANY_LOGO_ROLE,
            field_name=TENANT_COMPANY_LOGO_FIELD,
        )

    def get_landing_hero_asset(self):
        from shared.services.asset_attachment import (
            AssetAttachmentService,
            TENANT_LANDING_HERO_FIELD,
            TENANT_LANDING_HERO_ROLE,
        )

        return AssetAttachmentService.get_primary_asset(
            parent=self,
            role=TENANT_LANDING_HERO_ROLE,
            field_name=TENANT_LANDING_HERO_FIELD,
        )


class Domain(UUIDPrimaryKeyMixin, DomainMixin):
    is_custom = models.BooleanField(
        default=False,
        help_text="True for tenant-connected custom domains (non-platform subdomains).",
    )
    is_verified = models.BooleanField(
        default=True,
        help_text="Platform subdomains default to verified; custom domains verify via DNS TXT.",
    )
    verification_token = models.CharField(
        max_length=120,
        blank=True,
        default="",
        help_text="DNS TXT verification token required before activating a custom domain.",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True)

    class Meta:
        indexes = [
            models.Index(
                fields=["tenant", "is_primary", "id"],
                name="idx_domain_tenant_primary",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.domain:
            self.domain = self.domain.strip().lower()
        super().save(*args, **kwargs)
