"""Tenant Admin views for configuring entitled plugins and dispatching courier shipments."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.access.permissions import HasFeaturePermission
from apps.access.services.permissions import user_can
from apps.ecommerce.models import CourierShipment, EcommerceOrder
from apps.ecommerce.views.admin import scope_ecommerce_admin_queryset
from apps.integrations.models import TenantIntegrationConfig
from apps.integrations.registry import (
    META_CHILD_SLUGS,
    PLUGIN_CATEGORIES,
    SLUG_BKASH_PERSONAL,
    SLUG_GOOGLE_OAUTH,
    SLUG_META_OAUTH,
    SLUG_PATHAO,
    SLUG_STEADFAST,
    SLUG_STRIPE,
    get_plugin_definition,
    get_plugin_permission_classes,
)
from apps.integrations.services.config_service import (
    run_plugin_connection_test,
    save_tenant_plugin_config,
)
from apps.integrations.services.gating import (
    get_entitled_plugins_for_tenant,
    get_tenant_config,
    is_platform_plugin_ready,
    is_plugin_entitled_for_tenant,
    serialize_tenant_config,
)
from apps.integrations.services.google_oauth import get_google_callback_url_for_display
from apps.integrations.services.pathao import (
    dispatch_order_via_pathao,
    get_pathao_service_for_tenant,
    sync_pathao_shipment,
)
from apps.integrations.services.steadfast import (
    check_customer_fraud_for_tenant,
    dispatch_order_via_steadfast,
    sync_steadfast_shipment,
)
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode


def _public_webhook_base(request) -> str:
    base = (
        getattr(settings, "PUBLIC_FRONTEND_URL", "").strip()
        or getattr(settings, "BACKEND_BASE_URL", "").strip()
    ).rstrip("/")
    if not base:
        scheme = "https" if request.is_secure() else "http"
        base = f"{scheme}://{request.get_host()}"
    return base


def _webhook_url_for(request, tenant, slug: str, cfg: TenantIntegrationConfig | None) -> str:
    if tenant is None:
        return ""
    base = _public_webhook_base(request)
    if slug == SLUG_STEADFAST:
        token = cfg.get_secrets().get("webhook_token", "") if cfg else ""
        placeholder = token if token else "<save-config-to-generate-token>"
        return f"{base}/api/v1/integrations/webhooks/steadfast/{tenant.slug}/{placeholder}/"
    if slug == SLUG_PATHAO:
        return f"{base}/api/v1/integrations/webhooks/pathao/{tenant.slug}/"
    if slug == SLUG_STRIPE:
        return f"{base}/api/v1/integrations/webhooks/stripe/{tenant.slug}/"
    if slug in META_CHILD_SLUGS:
        return f"{base}/api/v1/integrations/webhooks/meta/"
    return ""


def _serialize_shipment(shipment: CourierShipment) -> dict:
    return {
        "id": str(shipment.id),
        "order_id": str(shipment.order_id),
        "provider": shipment.provider,
        "consignment_id": shipment.consignment_id,
        "tracking_code": shipment.tracking_code,
        "merchant_order_id": shipment.merchant_order_id,
        "status": shipment.status,
        "cod_amount": str(shipment.cod_amount),
        "delivery_fee": str(shipment.delivery_fee) if shipment.delivery_fee is not None else None,
        "recipient_snapshot": shipment.recipient_snapshot or {},
        "events": shipment.events or [],
        "last_synced_at": shipment.last_synced_at.isoformat() if shipment.last_synced_at else None,
        "created_at": shipment.created_at.isoformat(),
    }


class TenantIntegrationsListView(APIView):
    permission_classes = [HasFeaturePermission.require("integrations", "view")]

    @extend_schema(
        tags=["Integrations - Tenant"],
        summary="List strictly entitled third-party plugins for the current tenant",
    )
    def get(self, request):
        tenant = getattr(request, "tenant", None)
        entitled = get_entitled_plugins_for_tenant(tenant)
        # Also filter by the caller's role permission on each individual plugin key!
        visible_plugins = [
            p for p in entitled if user_can(request.user, p.feature_key, "view")
        ]
        configs = {
            c.slug: c
            for c in TenantIntegrationConfig.objects.filter(
                slug__in=[p.slug for p in visible_plugins]
            )
        }
        from apps.integrations.services.gating import resolve_meta_app_credentials
        from apps.integrations.services.meta_oauth import (
            get_meta_login_callback_url_for_display,
        )

        platform_google_ready, _ = is_platform_plugin_ready(SLUG_GOOGLE_OAUTH)
        meta_creds = resolve_meta_app_credentials(SLUG_META_OAUTH)
        platform_meta_ready = bool(
            meta_creds["is_enabled"] and meta_creds["app_id"] and meta_creds["app_secret"]
        )

        items = []
        used_categories = set()
        for plugin in visible_plugins:
            used_categories.add(plugin.category)
            cfg = configs.get(plugin.slug)
            if plugin.slug == SLUG_GOOGLE_OAUTH:
                callback_url = get_google_callback_url_for_display(
                    request=request, is_platform=False
                )
            elif plugin.slug == SLUG_META_OAUTH:
                callback_url = get_meta_login_callback_url_for_display(
                    request=request, is_platform=False
                )
            else:
                callback_url = ""
            webhook_url = _webhook_url_for(request, tenant, plugin.slug, cfg)
            can_edit = user_can(request.user, plugin.feature_key, "edit") and not getattr(
                tenant, "is_read_only", False
            )
            item = {
                **plugin.to_metadata_dict(),
                "can_edit": can_edit,
                "config": serialize_tenant_config(
                    plugin,
                    cfg,
                    webhook_url=webhook_url,
                    callback_url=callback_url,
                ),
            }
            if plugin.slug == SLUG_GOOGLE_OAUTH:
                item["platform_google_ready"] = platform_google_ready
            if plugin.slug == SLUG_META_OAUTH:
                item["platform_meta_ready"] = platform_meta_ready
            items.append(item)

        categories = [c for c in PLUGIN_CATEGORIES if c["slug"] in used_categories]
        return success_response(
            data={"categories": categories, "items": items},
            message="Tenant integrations retrieved.",
        )


class TenantIntegrationDetailView(APIView):
    def get_permissions(self):
        slug = self.kwargs.get("slug", "")
        level = "view" if self.request.method in ("GET", "HEAD", "OPTIONS") else "edit"
        return get_plugin_permission_classes(slug, level)

    @extend_schema(
        tags=["Integrations - Tenant"],
        summary="Retrieve configuration for a single entitled plugin",
    )
    def get(self, request, slug: str):
        plugin = get_plugin_definition(slug)
        tenant = getattr(request, "tenant", None)
        if plugin is None or not is_plugin_entitled_for_tenant(tenant, slug):
            return error_response(
                message="Integration is not available for this workspace.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        cfg = get_tenant_config(slug)
        callback_url = (
            get_google_callback_url_for_display(request=request, is_platform=False)
            if slug == SLUG_GOOGLE_OAUTH
            else ""
        )
        webhook_url = _webhook_url_for(request, tenant, slug, cfg)
        payload = {
            **plugin.to_metadata_dict(),
            "can_edit": user_can(request.user, plugin.feature_key, "edit")
            and not getattr(tenant, "is_read_only", False),
            "config": serialize_tenant_config(
                plugin, cfg, webhook_url=webhook_url, callback_url=callback_url
            ),
        }
        if slug == SLUG_GOOGLE_OAUTH:
            p_ready, _ = is_platform_plugin_ready(SLUG_GOOGLE_OAUTH)
            payload["platform_google_ready"] = p_ready
        return success_response(data=payload)

    @extend_schema(
        tags=["Integrations - Tenant"],
        summary="Save encrypted configuration and active toggle for an entitled plugin",
    )
    def patch(self, request, slug: str):
        plugin = get_plugin_definition(slug)
        tenant = getattr(request, "tenant", None)
        if plugin is None or not is_plugin_entitled_for_tenant(tenant, slug):
            return error_response(
                message="Integration is not available for this workspace.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        try:
            cfg = save_tenant_plugin_config(
                tenant=tenant,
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
        callback_url = (
            get_google_callback_url_for_display(request=request, is_platform=False)
            if slug == SLUG_GOOGLE_OAUTH
            else ""
        )
        webhook_url = _webhook_url_for(request, tenant, slug, cfg)
        return success_response(
            data=serialize_tenant_config(
                plugin, cfg, webhook_url=webhook_url, callback_url=callback_url
            ),
            message=f"{plugin.name} configuration saved.",
        )


class TenantIntegrationTestView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "integrations_test"

    def get_permissions(self):
        slug = self.kwargs.get("slug", "")
        return get_plugin_permission_classes(slug, "edit")

    @extend_schema(
        tags=["Integrations - Tenant"],
        summary="Run a live connectivity test for an entitled tenant plugin",
    )
    def post(self, request, slug: str):
        plugin = get_plugin_definition(slug)
        tenant = getattr(request, "tenant", None)
        if plugin is None or not is_plugin_entitled_for_tenant(tenant, slug):
            return error_response(
                message="Integration is not available for this workspace.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        cfg = get_tenant_config(slug)
        try:
            result = run_plugin_connection_test(
                slug=slug,
                cfg=cfg,
                is_platform=False,
                extra_params=request.data if isinstance(request.data, dict) else {},
                scope_name=tenant.schema_name if tenant else "tenant",
            )
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data=result, message=result.get("message", "Test succeeded."))


class TenantBkashPersonalQrView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def get_permissions(self):
        return get_plugin_permission_classes(SLUG_BKASH_PERSONAL, "edit")

    @extend_schema(
        tags=["Integrations - Tenant"],
        summary="Upload QR code image for bKash Personal checkout display",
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
        cfg, _ = TenantIntegrationConfig.objects.get_or_create(slug=SLUG_BKASH_PERSONAL)
        asset = AssetAttachmentService.replace_primary_asset(
            parent=cfg,
            uploaded_file=uploaded,
            role="thumbnail",
            field_name="bkash_personal_qr",
            actor=request.user,
        )
        return success_response(
            data={"qr_image": serialize_asset_summary(asset)},
            message="bKash Personal QR image uploaded.",
        )

    @extend_schema(
        tags=["Integrations - Tenant"],
        summary="Remove uploaded bKash Personal QR code image",
    )
    def delete(self, request):
        from shared.services.asset_attachment import AssetAttachmentService

        cfg = get_tenant_config(SLUG_BKASH_PERSONAL)
        if cfg is not None:
            AssetAttachmentService.clear_assets(
                parent=cfg, role="thumbnail", field_name="bkash_personal_qr"
            )
        return success_response(data={}, message="bKash Personal QR image removed.")


class PathaoLocationsView(APIView):
    def get_permissions(self):
        return get_plugin_permission_classes(SLUG_PATHAO, "view")

    @extend_schema(
        tags=["Integrations - Tenant"],
        summary="Fetch Pathao stores, cities, zones, or areas for order dispatch",
    )
    def get(self, request):
        tenant = getattr(request, "tenant", None)
        kind = (request.query_params.get("type") or "cities").strip().lower()
        try:
            service, _ = get_pathao_service_for_tenant(tenant)
            if kind == "stores":
                items = service.list_stores()
            elif kind == "cities":
                items = service.list_cities()
            elif kind == "zones":
                city_id = int(request.query_params.get("city_id") or 0)
                if not city_id:
                    raise ValueError("city_id is required.")
                items = service.list_zones(city_id)
            elif kind == "areas":
                zone_id = int(request.query_params.get("zone_id") or 0)
                if not zone_id:
                    raise ValueError("zone_id is required.")
                items = service.list_areas(zone_id)
            else:
                raise ValueError("Unsupported location type.")
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data={"items": items})


class PathaoPriceQuoteView(APIView):
    def get_permissions(self):
        return get_plugin_permission_classes(SLUG_PATHAO, "view")

    @extend_schema(
        tags=["Integrations - Tenant"],
        summary="Calculate Pathao delivery fee quote for an order destination",
    )
    def post(self, request):
        tenant = getattr(request, "tenant", None)
        body = request.data if isinstance(request.data, dict) else {}
        try:
            service, pub = get_pathao_service_for_tenant(tenant)
            store_id = int(body.get("store_id") or pub.get("store_id") or 0)
            city_id = int(body.get("recipient_city") or 0)
            zone_id = int(body.get("recipient_zone") or 0)
            if not all([store_id, city_id, zone_id]):
                raise ValueError("store_id, recipient_city, and recipient_zone are required.")
            quote = service.calculate_price(
                store_id=store_id,
                recipient_city=city_id,
                recipient_zone=zone_id,
                item_type=int(body.get("item_type") or pub.get("default_item_type") or 2),
                delivery_type=int(
                    body.get("delivery_type") or pub.get("default_delivery_type") or 48
                ),
                item_weight=float(body.get("item_weight") or 0.5),
            )
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data=quote)


class CourierOrderDispatchView(APIView):
    def get_permissions(self):
        provider = self.kwargs.get("provider", "")
        return [
            HasFeaturePermission.require("ecommerce_orders", "edit")(),
            *get_plugin_permission_classes(provider, "edit"),
        ]

    @extend_schema(
        tags=["Integrations - Tenant"],
        summary="Dispatch an ecommerce order via SteadFast or Pathao Courier",
    )
    def post(self, request, provider: str, order_id):
        tenant = getattr(request, "tenant", None)
        if provider not in (SLUG_STEADFAST, SLUG_PATHAO):
            return error_response(
                message=f"Unsupported courier provider '{provider}'.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        order = (
            scope_ecommerce_admin_queryset(
                EcommerceOrder.objects.prefetch_related("lines"),
                request.user,
                branch_field="branch_id",
            )
            .filter(pk=order_id)
            .first()
        )
        if order is None:
            return error_response(
                message="Order not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )

        body = request.data if isinstance(request.data, dict) else {}
        cod_raw = body.get("cod_amount")
        cod_decimal: Decimal | None = None
        if cod_raw is not None and str(cod_raw).strip() != "":
            try:
                cod_decimal = Decimal(str(cod_raw))
            except InvalidOperation:
                return error_response(
                    message="Invalid cod_amount.",
                    error_code=str(ErrorCode.VALIDATION_ERROR),
                    http_status=status.HTTP_400_BAD_REQUEST,
                )

        try:
            if provider == SLUG_STEADFAST:
                shipment = dispatch_order_via_steadfast(
                    tenant=tenant,
                    order=order,
                    recipient_name=str(body.get("recipient_name") or ""),
                    recipient_phone=str(body.get("recipient_phone") or ""),
                    recipient_address=str(body.get("recipient_address") or ""),
                    cod_amount=cod_decimal,
                    note=str(body.get("note") or ""),
                )
            else:
                shipment = dispatch_order_via_pathao(
                    tenant=tenant,
                    order=order,
                    store_id=body.get("store_id"),
                    recipient_name=str(body.get("recipient_name") or ""),
                    recipient_phone=str(body.get("recipient_phone") or ""),
                    recipient_address=str(body.get("recipient_address") or ""),
                    recipient_city=int(body.get("recipient_city") or 0),
                    recipient_zone=int(body.get("recipient_zone") or 0),
                    recipient_area=(
                        int(body["recipient_area"]) if body.get("recipient_area") else None
                    ),
                    delivery_type=(
                        int(body["delivery_type"]) if body.get("delivery_type") else None
                    ),
                    item_type=int(body["item_type"]) if body.get("item_type") else None,
                    item_quantity=(
                        int(body["item_quantity"]) if body.get("item_quantity") else None
                    ),
                    item_weight=float(body.get("item_weight") or 0.5),
                    amount_to_collect=cod_decimal,
                    special_instruction=str(body.get("note") or ""),
                )
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        return success_response(
            data=_serialize_shipment(shipment),
            message=f"Parcel booked with {shipment.get_provider_display()}.",
            http_status=status.HTTP_201_CREATED,
        )


class CourierShipmentSyncView(APIView):
    permission_classes = [HasFeaturePermission.require("ecommerce_orders", "edit")]

    @extend_schema(
        tags=["Integrations - Tenant"],
        summary="Manually refresh delivery status for a courier shipment",
    )
    def post(self, request, shipment_id):
        tenant = getattr(request, "tenant", None)
        shipment = (
            scope_ecommerce_admin_queryset(
                CourierShipment.objects.select_related("order"),
                request.user,
                branch_field="order__branch_id",
            )
            .filter(pk=shipment_id)
            .first()
        )
        if shipment is None:
            return error_response(
                message="Shipment not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        if not user_can(
            request.user,
            "integration_steadfast"
            if shipment.provider == SLUG_STEADFAST
            else "integration_pathao",
            "view",
        ):
            return error_response(
                message="Permission denied for this courier integration.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        try:
            if shipment.provider == SLUG_STEADFAST:
                shipment = sync_steadfast_shipment(tenant=tenant, shipment=shipment)
            else:
                shipment = sync_pathao_shipment(tenant=tenant, shipment=shipment)
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=_serialize_shipment(shipment),
            message="Courier status synchronized.",
        )


class SteadFastFraudCheckView(APIView):
    """Lookup customer delivery & cancellation history on SteadFast Courier by phone."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "integrations_test"

    def get_permissions(self):
        return get_plugin_permission_classes(SLUG_STEADFAST, "view")

    @extend_schema(
        tags=["Integrations - Tenant"],
        summary="Check customer delivery & fraud history via SteadFast Courier by mobile number",
    )
    def get(self, request):
        tenant = getattr(request, "tenant", None)
        phone = (request.query_params.get("phone") or "").strip()
        if not phone:
            return error_response(
                message="Customer mobile number (?phone=...) is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        force_refresh = (request.query_params.get("refresh") or "").lower() in (
            "1",
            "true",
            "yes",
        )
        try:
            result = check_customer_fraud_for_tenant(
                tenant=tenant,
                phone=phone,
                force_refresh=force_refresh,
            )
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=result,
            message="SteadFast customer delivery history retrieved.",
        )
