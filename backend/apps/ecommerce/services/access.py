from apps.ecommerce.models import StorefrontSettings
from apps.tenancy.services.features import tenant_has_feature
from apps.tenancy.services.landing import (
    TenantLandingService,
    package_landing_customizable,
    package_landing_entitled,
)

DEFAULT_STOREFRONT_SECTIONS = [
    "announcement",
    "hero",
    "categories",
    "featured",
    "new",
    "stories",
    "assurances",
    "reviews",
    "newsletter",
]


def get_storefront_settings() -> StorefrontSettings:
    settings_row, _ = StorefrontSettings.objects.get_or_create(
        defaults={"enabled": True, "is_published": True}
    )
    return settings_row


def resolved_storefront_layout(tenant, settings_row: StorefrontSettings | None = None):
    """Essential uses a fixed layout; Advance/Enterprise may reorder and hide sections."""
    settings_row = settings_row or get_storefront_settings()
    if not package_landing_customizable(tenant):
        visibility = {key: True for key in DEFAULT_STOREFRONT_SECTIONS}
        return visibility, list(DEFAULT_STOREFRONT_SECTIONS)
    visibility = {key: True for key in DEFAULT_STOREFRONT_SECTIONS}
    raw_visibility = settings_row.section_visibility or {}
    if isinstance(raw_visibility, dict):
        for key, value in raw_visibility.items():
            if key in visibility:
                visibility[key] = bool(value)
    order = [
        key
        for key in (settings_row.section_order or DEFAULT_STOREFRONT_SECTIONS)
        if key in visibility
    ]
    for key in DEFAULT_STOREFRONT_SECTIONS:
        if key not in order:
            order.append(key)
    return visibility, order


def storefront_is_publicly_available(tenant) -> bool:
    if tenant is None:
        return False
    if not TenantLandingService.landing_page_enabled(tenant):
        return False
    if not package_landing_entitled(tenant):
        return False
    if not tenant_has_feature(tenant, "storefront"):
        return False
    settings_row = get_storefront_settings()
    return bool(settings_row.enabled)
