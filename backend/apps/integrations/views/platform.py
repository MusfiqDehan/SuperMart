"""Platform Admin views for governing third-party plugins & platform credentials."""

from __future__ import annotations

from django.conf import settings
from django_tenants.utils import get_public_schema_name, schema_context
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.integrations.models import PlatformIntegrationConfig
from apps.integrations.registry import (
    META_CHILD_SLUGS,
    PLUGIN_CATEGORIES,
    SLUG_BKASH_PERSONAL,
    SLUG_GOOGLE_OAUTH,
    SLUG_META_OAUTH,
    SLUG_META_SUITE,
    SLUG_STRIPE,
    SLUG_THREADS,
    get_plugin_definition,
)
from apps.integrations.services.config_service import (
    run_plugin_connection_test,
    save_platform_plugin_config,
)
from apps.integrations.services.gating import (
    get_platform_config,
    get_platform_plugin_detail,
    get_platform_plugin_list,
    serialize_platform_config,
    update_platform_plugin_access,
)
from apps.integrations.services.google_oauth import (
    PORTAL_PLATFORM,
    get_google_callback_url_for_display,
    is_google_login_available,
)
from apps.integrations.services.meta.client import (
    get_meta_callback_url,
    get_meta_webhook_url,
)
from apps.integrations.services.meta_oauth import (
    get_meta_data_deletion_url_for_display,
    get_meta_login_callback_url_for_display,
    is_meta_login_available,
)
from apps.tenancy.permissions import IsPlatformFeaturePermission
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode


def _platform_webhook_url_for(request, slug: str) -> str:
    if slug in (SLUG_META_SUITE, *META_CHILD_SLUGS):
        return get_meta_webhook_url(request)
    if slug != SLUG_STRIPE:
        return ""
    base = (
        getattr(settings, "PUBLIC_FRONTEND_URL", "").strip()
        or getattr(settings, "BACKEND_BASE_URL", "").strip()
    ).rstrip("/")
    if not base:
        scheme = "https" if request.is_secure() else "http"
        base = f"{scheme}://{request.get_host()}"
    return f"{base}/api/v1/integrations/webhooks/stripe/platform/"


def _platform_callback_url_for(request, slug: str) -> str:
    if slug == SLUG_GOOGLE_OAUTH:
        return get_google_callback_url_for_display(request=request, is_platform=True)
    if slug == SLUG_META_OAUTH:
        return get_meta_login_callback_url_for_display(request=request, is_platform=True)
    if slug == SLUG_THREADS:
        return get_meta_callback_url(request, "/api/v1/integrations/threads/callback/")
    if slug in (SLUG_META_SUITE, *META_CHILD_SLUGS):
        return get_meta_callback_url(request, "/api/v1/integrations/meta/callback/")
    return ""


class PlatformIntegrationsListView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.integrations", "view")
    ]

    @extend_schema(
        tags=["Integrations - Platform Admin"],
        summary="List all third-party plugins with governance & adoption status",
    )
    def get(self, request):
        plugins = get_platform_plugin_list()
        for item in plugins:
            cb = _platform_callback_url_for(request, item["slug"])
            if cb:
                item["callback_url"] = cb
            wh = _platform_webhook_url_for(request, item["slug"])
            if wh:
                item["webhook_url"] = wh
                if item.get("platform_config"):
                    item["platform_config"]["webhook_url"] = wh
        return success_response(
            data={
                "categories": PLUGIN_CATEGORIES,
                "items": plugins,
            },
            message="Platform integrations retrieved.",
        )


class PlatformIntegrationDetailView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.integrations", "view")
    ]

    @extend_schema(
        tags=["Integrations - Platform Admin"],
        summary="Retrieve detailed plugin governance matrix and platform config",
    )
    def get(self, request, slug: str):
        search = (request.query_params.get("search") or "").strip()
        detail = get_platform_plugin_detail(slug, tenant_search=search)
        if detail is None:
            return error_response(
                message=f"Unknown integration '{slug}'.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        cb = _platform_callback_url_for(request, slug)
        if cb:
            detail["callback_url"] = cb
        wh = _platform_webhook_url_for(request, slug)
        if wh:
            detail["webhook_url"] = wh
            if detail.get("platform_config"):
                detail["platform_config"]["webhook_url"] = wh
        if slug == SLUG_META_OAUTH:
            detail["data_deletion_url"] = get_meta_data_deletion_url_for_display(request=request)
        if slug == SLUG_META_SUITE:
            detail["threads_callback_url"] = get_meta_callback_url(
                request, "/api/v1/integrations/threads/callback/"
            )
            detail["meta_login_callback_url"] = get_meta_login_callback_url_for_display(
                request=request, is_platform=True
            )
        return success_response(data=detail, message="Integration details retrieved.")


class PlatformIntegrationAccessView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.integrations", "edit")
    ]

    @extend_schema(
        tags=["Integrations - Platform Admin"],
        summary="Update global toggle, plan entitlements, and per-tenant overrides for a plugin",
    )
    def patch(self, request, slug: str):
        if get_plugin_definition(slug) is None:
            return error_response(
                message=f"Unknown integration '{slug}'.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        body = request.data if isinstance(request.data, dict) else {}
        try:
            detail = update_platform_plugin_access(
                slug=slug,
                request=request,
                global_enabled=body.get("global_enabled"),
                package_ids=body.get("package_ids"),
                tenant_overrides=body.get("tenant_overrides"),
                cascade_children=bool(body.get("cascade_children", False)),
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=detail,
            message="Integration access hierarchy updated.",
        )


class PlatformIntegrationConfigView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.integrations", "edit")
    ]

    @extend_schema(
        tags=["Integrations - Platform Admin"],
        summary="Save encrypted Platform-level credentials & flags for a plugin",
    )
    def patch(self, request, slug: str):
        plugin = get_plugin_definition(slug)
        if plugin is None:
            return error_response(
                message=f"Unknown integration '{slug}'.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        try:
            cfg = save_platform_plugin_config(
                slug=slug,
                data=request.data if isinstance(request.data, dict) else {},
                request=request,
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=serialize_platform_config(
                plugin,
                cfg,
                webhook_url=_platform_webhook_url_for(request, slug),
            ),
            message=f"{plugin.name} platform configuration saved.",
        )


class PlatformIntegrationTestView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.integrations", "edit")
    ]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "integrations_test"

    @extend_schema(
        tags=["Integrations - Platform Admin"],
        summary="Run live connectivity test for a Platform-level integration",
    )
    def post(self, request, slug: str):
        plugin = get_plugin_definition(slug)
        if plugin is None or not plugin.supports_platform_config:
            return error_response(
                message=f"Platform test is not supported for '{slug}'.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        cfg = get_platform_config(slug)
        try:
            result = run_plugin_connection_test(
                slug=slug,
                cfg=cfg,
                is_platform=True,
                extra_params=request.data if isinstance(request.data, dict) else {},
                scope_name="platform",
            )
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data=result, message=result.get("message", "Test succeeded."))


class PlatformBkashPersonalQrView(APIView):
    """Upload or remove the Platform bKash Personal QR code for SaaS subscription checkout."""

    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.integrations", "edit")
    ]

    @extend_schema(
        tags=["Integrations - Platform Admin"],
        summary="Upload Platform bKash Personal QR code image for SaaS subscription checkout",
    )
    def post(self, request):
        from shared.services.asset_attachment import (
            AssetAttachmentService,
            serialize_asset_summary,
        )

        uploaded = request.FILES.get("file") or request.FILES.get("image")
        if uploaded is None:
            return error_response(
                message="QR image file is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        with schema_context(get_public_schema_name()):
            cfg, _ = PlatformIntegrationConfig.objects.get_or_create(
                slug=SLUG_BKASH_PERSONAL
            )
            asset = AssetAttachmentService.replace_primary_asset(
                parent=cfg,
                uploaded_file=uploaded,
                role="thumbnail",
                field_name="bkash_personal_qr",
                actor=request.user,
            )
            return success_response(
                data={"qr_image": serialize_asset_summary(asset)},
                message="Platform bKash Personal QR image uploaded.",
            )

    @extend_schema(
        tags=["Integrations - Platform Admin"],
        summary="Remove uploaded Platform bKash Personal QR code image",
    )
    def delete(self, request):
        from shared.services.asset_attachment import AssetAttachmentService

        with schema_context(get_public_schema_name()):
            cfg = PlatformIntegrationConfig.objects.filter(
                slug=SLUG_BKASH_PERSONAL
            ).first()
            if cfg is not None:
                AssetAttachmentService.clear_assets(
                    parent=cfg, role="thumbnail", field_name="bkash_personal_qr"
                )
        return success_response(data={}, message="Platform bKash Personal QR image removed.")


class PlatformAuthProvidersView(APIView):
    """Public endpoint telling /platform/login whether Google OAuth is enabled."""

    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Check enabled external auth providers for Platform Admin login",
    )
    def get(self, request):
        return success_response(
            data={
                "google_oauth_enabled": is_google_login_available(portal=PORTAL_PLATFORM),
                "meta_oauth_enabled": is_meta_login_available(portal=PORTAL_PLATFORM),
            }
        )
