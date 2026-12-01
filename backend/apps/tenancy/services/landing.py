"""Tenant public landing page assembly and metadata helpers."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from django_tenants.utils import get_public_schema_name, schema_context

from apps.billing.models import Package
from apps.tenancy.models import Tenant
from shared.services.asset_attachment import serialize_asset_summary

LANDING_PAGE_METADATA_KEY = "landing_page"
MAX_FEATURE_HIGHLIGHTS = 8
MAX_FOOTER_LINKS = 10

DEFAULT_LANDING_PAGE: dict[str, Any] = {
    "headline": "",
    "description": "",
    "primary_cta": {"label": "Sign In", "url": "/signin"},
    "secondary_cta": None,
    "feature_highlights": [],
    "social_links": {},
    "footer_links": [],
}


def package_landing_entitled(tenant: Tenant | None) -> bool:
    """Whether the tenant's package includes a public landing/storefront."""
    if tenant is None:
        return False
    with schema_context(get_public_schema_name()):
        pkg = (
            Package.objects.filter(slug=tenant.plan, is_active=True)
            .only("landing_entitled")
            .first()
        )
        if pkg is not None:
            return bool(pkg.landing_entitled)
        return True


def package_landing_customizable(tenant: Tenant | None) -> bool:
    """Advance/Enterprise may reorder storefront sections; Essential may not."""
    if tenant is None:
        return False
    with schema_context(get_public_schema_name()):
        pkg = (
            Package.objects.filter(slug=tenant.plan, is_active=True)
            .only("landing_customizable")
            .first()
        )
        return bool(pkg and pkg.landing_customizable)


class TenantLandingService:
    @staticmethod
    def landing_page_enabled(tenant: Tenant) -> bool:
        return bool(tenant.landing_page_enabled and tenant.allows_user_entry())

    @staticmethod
    def get_landing_page_metadata(tenant: Tenant) -> dict[str, Any]:
        metadata = tenant.metadata if isinstance(tenant.metadata, dict) else {}
        stored = metadata.get(LANDING_PAGE_METADATA_KEY)
        merged = deepcopy(DEFAULT_LANDING_PAGE)
        if isinstance(stored, dict):
            for key in merged:
                if key in stored:
                    merged[key] = stored[key]
                if merged[key] is None:
                    merged[key] = DEFAULT_LANDING_PAGE[key]
        # A tenant that has never configured its landing page still gets a
        # real, distinct page instead of blank headline/description text.
        if not merged.get("headline"):
            merged["headline"] = f"Welcome to {tenant.name}"
        if not merged.get("description"):
            merged["description"] = (
                f"Shop {tenant.name} online. Browse published products, check out "
                "as a guest or with an account, and pay with cash on delivery or "
                "SSLCommerz — the same live stock your cashiers use."
            )
        return merged

    @staticmethod
    def set_landing_page_metadata(
        tenant: Tenant, payload: dict[str, Any]
    ) -> dict[str, Any]:
        metadata = tenant.metadata if isinstance(tenant.metadata, dict) else {}
        metadata = {**metadata, LANDING_PAGE_METADATA_KEY: payload}
        with schema_context(get_public_schema_name()):
            Tenant.objects.filter(pk=tenant.pk).update(
                metadata=metadata,
            )
            tenant.metadata = metadata
        return payload

    @staticmethod
    def get_public_payload(tenant: Tenant) -> dict[str, Any]:
        return {
            "name": tenant.name,
            "slug": tenant.slug,
            "company_logo": serialize_asset_summary(tenant.get_company_logo_asset()),
            "hero_image": serialize_asset_summary(tenant.get_landing_hero_asset()),
            "landing_page": TenantLandingService.get_landing_page_metadata(tenant),
        }
