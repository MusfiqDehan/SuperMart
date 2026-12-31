"""Public tenant host resolver, platform branding, subdomain check, and contact lead capture."""

from __future__ import annotations

from django.core.cache import cache
from django.db import connection
from django.db.utils import ProgrammingError
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework import serializers, status
from rest_framework.throttling import ScopedRateThrottle

from apps.tenancy.models import ContactInquiry, Domain, PlatformSettings
from apps.tenancy.services.features import tenant_has_feature
from apps.tenancy.services.registration import (
    TenantRegistrationService,
    full_domain_for_subdomain,
)
from apps.tenancy.theme_colors import DEFAULT_PRIMARY_COLOR, DEFAULT_SECONDARY_COLOR
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.services.asset_attachment import serialize_asset_summary
from shared.views.public import PublicAPIView

PLATFORM_BRANDING_CACHE_KEY = "supermart:public:platform_branding"


def get_public_platform_branding_payload() -> dict:
    cached = cache.get(PLATFORM_BRANDING_CACHE_KEY)
    if isinstance(cached, dict):
        return cached
    favicon = None
    social_cover = None
    with schema_context(get_public_schema_name()):
        ps = PlatformSettings.objects.first()
        if ps is not None:
            try:
                favicon = serialize_asset_summary(ps.get_favicon_asset())
            except ProgrammingError:
                favicon = None
            try:
                social_cover = serialize_asset_summary(ps.get_social_cover_asset())
            except ProgrammingError:
                social_cover = None
    payload = {
        "primary_color": (ps.primary_color if ps and ps.primary_color else DEFAULT_PRIMARY_COLOR),
        "secondary_color": (
            ps.secondary_color if ps and ps.secondary_color else DEFAULT_SECONDARY_COLOR
        ),
        "default_currency": (ps.default_currency if ps and ps.default_currency else "USD"),
        "favicon": favicon,
        "social_cover": social_cover,
    }
    cache.set(PLATFORM_BRANDING_CACHE_KEY, payload, timeout=60)
    return payload


class PublicPlatformBrandingView(PublicAPIView):
    """Lightweight unauthenticated platform brand palette endpoint for marketing & SSR."""

    def get(self, request):
        return success_response(
            data=get_public_platform_branding_payload(),
            message="Platform branding retrieved.",
        )


class PublicSubdomainCheckView(PublicAPIView):
    """Real-time subdomain availability probe for the landing page Claim Your Store bar."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "tenant_registration"

    def get(self, request):
        raw = (request.query_params.get("subdomain") or "").strip().lower()
        if not raw:
            return success_response(
                data={
                    "subdomain": "",
                    "valid": False,
                    "available": False,
                    "full_domain": "",
                    "reason": "Enter a store address to check availability.",
                },
                message="Subdomain check complete.",
            )
        try:
            normalized = TenantRegistrationService.validate_subdomain(raw)
        except ValueError as exc:
            return success_response(
                data={
                    "subdomain": raw,
                    "valid": False,
                    "available": False,
                    "full_domain": "",
                    "reason": str(exc),
                },
                message="Subdomain validation failed.",
            )

        available = TenantRegistrationService.subdomain_available(
            normalized, request=request
        )
        full_domain = full_domain_for_subdomain(normalized, request=request)
        return success_response(
            data={
                "subdomain": normalized,
                "valid": True,
                "available": available,
                "full_domain": full_domain,
                "reason": "" if available else "This store address is already claimed.",
            },
            message="Subdomain availability checked.",
        )


class PublicTenantResolveView(PublicAPIView):
    """Lightweight unauthenticated tenant status/branding/theme probe for Next.js SSR."""

    def get(self, request):
        public_schema = get_public_schema_name()
        schema_name = getattr(connection, "schema_name", public_schema)
        tenant = getattr(request, "tenant", None)
        host = (request.get_host() or "").split(":", 1)[0].strip().lower()
        platform_branding = get_public_platform_branding_payload()

        if schema_name == public_schema or tenant is None:
            return success_response(
                data={
                    "scope": "public",
                    "host": host,
                    "resolved": False,
                    "platform_primary_color": platform_branding["primary_color"],
                    "platform_secondary_color": platform_branding["secondary_color"],
                    "platform_favicon": platform_branding.get("favicon"),
                    "platform_social_cover": platform_branding.get("social_cover"),
                },
                message="Public scope.",
            )

        # Verify custom domain is verified before exposing storefront
        with schema_context(public_schema):
            dom = Domain.objects.filter(domain__iexact=host, tenant=tenant).first()
            if dom is not None and dom.is_custom and not dom.is_verified:
                return error_response(
                    message="Custom domain is not verified yet.",
                    error_code=str(ErrorCode.TENANT_NOT_FOUND),
                    http_status=status.HTTP_404_NOT_FOUND,
                )

        storefront_enabled = False
        active_theme = "supermarket"
        storefront_logo = None
        favicon = None
        social_cover = None
        try:
            from apps.ecommerce.models import StorefrontSettings

            sf = StorefrontSettings.objects.first()
            if sf is not None:
                storefront_enabled = bool(sf.enabled)
                active_theme = getattr(sf, "active_theme", "supermarket") or "supermarket"
                if hasattr(sf, "get_logo_asset"):
                    storefront_logo = serialize_asset_summary(sf.get_logo_asset())
                if hasattr(sf, "get_favicon_asset"):
                    favicon = serialize_asset_summary(sf.get_favicon_asset())
                if hasattr(sf, "get_social_cover_asset"):
                    social_cover = serialize_asset_summary(sf.get_social_cover_asset())
        except Exception:
            pass

        try:
            company_logo = serialize_asset_summary(tenant.get_company_logo_asset())
        except ProgrammingError:
            company_logo = None

        eff_primary, eff_secondary = tenant.get_effective_brand_colors()
        pwa_installable = tenant_has_feature(tenant, "pwa_installable")

        google_staff_oauth_enabled = False
        google_storefront_oauth_enabled = False
        meta_staff_oauth_enabled = False
        meta_storefront_oauth_enabled = False
        try:
            from apps.integrations.services.google_oauth import (
                PORTAL_STOREFRONT,
                PORTAL_TENANT_STAFF,
                is_google_login_available,
            )
            from apps.integrations.services.meta_oauth import is_meta_login_available

            google_staff_oauth_enabled = is_google_login_available(
                portal=PORTAL_TENANT_STAFF, tenant=tenant
            )
            google_storefront_oauth_enabled = is_google_login_available(
                portal=PORTAL_STOREFRONT, tenant=tenant
            )
            meta_staff_oauth_enabled = is_meta_login_available(
                portal=PORTAL_TENANT_STAFF, tenant=tenant
            )
            meta_storefront_oauth_enabled = is_meta_login_available(
                portal=PORTAL_STOREFRONT, tenant=tenant
            )
        except Exception:
            pass

        return success_response(
            data={
                "scope": "tenant",
                "host": host,
                "resolved": True,
                "id": str(tenant.id),
                "name": tenant.name,
                "slug": tenant.slug,
                "schema_name": tenant.schema_name,
                "status": tenant.status,
                "is_enabled": bool(tenant.is_enabled),
                "is_read_only": bool(tenant.is_read_only),
                "allows_entry": bool(tenant.allows_user_entry()),
                "landing_page_enabled": bool(tenant.landing_page_enabled),
                "storefront_enabled": storefront_enabled,
                "pwa_installable": bool(pwa_installable),
                "active_theme": active_theme,
                "primary_color": eff_primary,
                "secondary_color": eff_secondary,
                "uses_platform_branding": bool(tenant.uses_platform_branding),
                "platform_primary_color": platform_branding["primary_color"],
                "platform_secondary_color": platform_branding["secondary_color"],
                "company_logo": company_logo,
                "storefront_logo": storefront_logo,
                "favicon": favicon,
                "social_cover": social_cover,
                "app_releases": (
                    tenant.app_releases
                    if pwa_installable and isinstance(tenant.app_releases, dict)
                    else {}
                ),
                "google_staff_oauth_enabled": google_staff_oauth_enabled,
                "google_storefront_oauth_enabled": google_storefront_oauth_enabled,
                "meta_staff_oauth_enabled": meta_staff_oauth_enabled,
                "meta_storefront_oauth_enabled": meta_storefront_oauth_enabled,
            },
            message="Tenant resolved.",
        )


class ContactInquiryCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactInquiry
        fields = ["name", "email", "company", "phone", "plan_interest", "message"]


class PublicContactInquiryView(PublicAPIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "tenant_registration"

    def post(self, request):
        serializer = ContactInquiryCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with schema_context(get_public_schema_name()):
            inquiry = serializer.save()
        return success_response(
            data={
                "id": str(inquiry.id),
                "status": inquiry.status,
                "created_at": inquiry.created_at,
            },
            message="Thank you. Our team has received your inquiry.",
            http_status=status.HTTP_201_CREATED,
        )
