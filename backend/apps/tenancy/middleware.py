"""
Tenant resolution middleware for hostless API clients (e.g. mobile apps).

Authenticated requests read tenant_schema from the signed JWT.
Unauthenticated public endpoints may use X-Tenant-Schema or X-Tenant-Subdomain.
"""

from django.conf import settings
from django.db import connection
from django.http import Http404, JsonResponse
from django.urls import set_urlconf
from django_tenants.middleware.main import TenantMainMiddleware
from django_tenants.utils import get_public_schema_name

from shared.cache.helpers import DOMAIN_TTL, domain_schema_key, get_cached_value
from shared.responses.error_codes import ErrorCode

from apps.tenancy.models import Domain

_SAFE_HTTP_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

# Session/auth paths that remain callable even when a tenant is in read-only mode
# so staff and shoppers can still sign in, refresh tokens, and sign out to view data.
_READ_ONLY_EXEMPT_PREFIXES = (
    "/api/v1/platform-owner/",
    "/api/v1/tenancy/auth/",
    "/api/v1/ecommerce/storefront/auth/",
    "/api/v1/integrations/google/handoff/exchange/",
    "/api/v1/integrations/webhooks/",
)

# Paths served only from PUBLIC_SCHEMA_URLCONF and the public PostgreSQL schema.
_PUBLIC_SCHEMA_PATH_PREFIXES = (
    "/api/v1/platform-owner/",
    "/api/v1/tenancy/register/",
    "/api/v1/tenancy/tokens/",
    "/api/v1/tenancy/password/setup/",
    "/api/v1/tenancy/password/reset/",
    "/api/v1/tenancy/auth/",
    "/api/v1/tenancy/public/contact/",
    "/api/v1/billing/subscription/success/",
    "/api/v1/billing/subscription/fail/",
    "/api/v1/billing/subscription/cancel/",
    "/api/v1/billing/subscription/ipn/",
    "/api/v1/ecommerce/payments/",
    "/api/v1/integrations/webhooks/",
)


def _force_public_schema_path(request) -> bool:
    path = getattr(request, "path", "") or ""
    return path.startswith(_PUBLIC_SCHEMA_PATH_PREFIXES)


def _derive_schema_from_subdomain(subdomain: str) -> str:
    return (subdomain or "").strip().lower().replace("-", "_")


class MobileAwareTenantMainMiddleware(TenantMainMiddleware):
    """TenantMainMiddleware that also honours JWT/header tenant hints."""

    @staticmethod
    def setup_url_routing(request, force_public=False):
        """Ensure tenant hosts always resolve against ROOT_URLCONF when appropriate."""
        TenantMainMiddleware.setup_url_routing(request, force_public=force_public)
        if not getattr(request, "urlconf", None):
            request.urlconf = settings.ROOT_URLCONF
        set_urlconf(request.urlconf)

    def process_request(self, request):
        if _force_public_schema_path(request):
            connection.set_schema_to_public()
            self.setup_url_routing(request, force_public=True)
            return None

        result = super().process_request(request)

        # SHOW_PUBLIC_IF_NO_TENANT_FOUND lets an unresolvable host fall back to the
        # public schema. That is required for the public API, but when the caller
        # explicitly named a tenant (JWT claim or X-Tenant-* header) and we still
        # landed on public, the tenant's Domain row is missing or stale. Serving the
        # request anyway 403s every feature-gated endpoint while IsAuthenticated-only
        # ones keep returning 200 -- the "random permission errors" symptom. Fail
        # loudly instead, so the cause is visible.
        hinted = self._hint_schema(request)
        public = get_public_schema_name()
        if hinted and hinted != public and connection.schema_name == public:
            raise Http404(
                f"No tenant found for schema '{hinted}'. The tenant's Domain row is "
                "missing or does not match the request host."
            )
        return result

    def _schema_from_token(self, request):
        auth = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth.startswith("Bearer "):
            return None
        raw = auth.split(" ", 1)[1].strip()
        if not raw:
            return None
        try:
            from rest_framework_simplejwt.tokens import AccessToken

            token = AccessToken(raw)
        except Exception:
            return None
        return token.get("tenant_schema") or None

    def _schema_from_header(self, request):
        # Only the subdomain hint is accepted from clients. The raw
        # X-Tenant-Schema header used to let any caller address arbitrary
        # schema names; no shipped client uses it.
        subdomain = (request.META.get("HTTP_X_TENANT_SUBDOMAIN") or "").strip().lower()
        if subdomain:
            return _derive_schema_from_subdomain(subdomain)
        return None

    def _hint_schema(self, request):
        return self._schema_from_token(request) or self._schema_from_header(request)

    def get_tenant(self, domain_model, hostname):
        domain = (
            domain_model.objects.select_related("tenant")
            .exclude(is_custom=True, is_verified=False)
            .get(domain=hostname)
        )
        return domain.tenant

    def _domain_for_schema(self, schema: str) -> str | None:
        return get_cached_value(
            domain_schema_key(schema),
            DOMAIN_TTL,
            lambda: (
                Domain.objects.filter(tenant__schema_name=schema)
                .exclude(is_custom=True, is_verified=False)
                .order_by("-is_primary", "id")
                .values_list("domain", flat=True)
                .first()
            ),
        )

    def hostname_from_request(self, request):
        if _force_public_schema_path(request):
            return super().hostname_from_request(request)
        schema = self._hint_schema(request)
        if schema and schema != get_public_schema_name():
            domain = self._domain_for_schema(schema)
            if domain:
                return domain
        return super().hostname_from_request(request)


class TenantReadOnlyMiddleware:
    """Block all mutating HTTP requests (POST/PUT/PATCH/DELETE) for read-only tenants."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method not in _SAFE_HTTP_METHODS:
            path = getattr(request, "path", "") or ""
            if not path.startswith(_READ_ONLY_EXEMPT_PREFIXES):
                tenant = getattr(request, "tenant", None)
                public_schema = get_public_schema_name()
                if (
                    tenant is not None
                    and getattr(tenant, "schema_name", public_schema) != public_schema
                    and getattr(tenant, "is_read_only", False)
                ):
                    return JsonResponse(
                        {
                            "success": False,
                            "message": "This tenant is currently in read-only mode. Only viewing is allowed.",
                            "error_code": str(ErrorCode.TENANT_READ_ONLY),
                            "data": None,
                        },
                        status=403,
                    )
        return self.get_response(request)
