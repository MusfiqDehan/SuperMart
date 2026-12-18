from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.views import APIView

from apps.platform_owner.openapi import PLATFORM_OWNER_TAG
from apps.tenancy.permissions import IsPlatformFeaturePermission
from apps.tenancy.serializers import TenantListSerializer, TenantUpdateSerializer
from apps.tenancy.services import TenantAdministrationService
from drf_spectacular.utils import OpenApiResponse, extend_schema
from shared.openapi import document_crud_view, envelope_responses
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.services import (
    AssetAttachmentService,
    TENANT_COMPANY_LOGO_FIELD,
    TENANT_COMPANY_LOGO_ROLE,
    serialize_asset_summary,
)
from shared.views import ModelCRUDView


@document_crud_view(
    tags=[PLATFORM_OWNER_TAG],
    operations={
        "GET": {
            "summary": "List tenants (platform owner)",
            "description": (
                "Returns a cursor-paginated list of tenants for platform operators. "
                "Supports ?search= (name, email, slug) and ?status= (active, suspended, "
                "cancelled, inactive) query params. Requires platform.tenants view permission."
            ),
            "responses": {
                status.HTTP_200_OK: OpenApiResponse(
                    description="Cursor-paginated tenant list envelope."
                ),
            },
        },
    },
)
class PlatformTenantListView(ModelCRUDView):
    http_method_names = ["get", "head", "options"]
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.tenants", "view")
    ]
    serializer_class = TenantListSerializer

    def get_queryset(self):
        search = self.request.query_params.get("search", "")
        status_filter = self.request.query_params.get("status", "")
        return TenantAdministrationService.list_tenants_queryset(
            search=search, status=status_filter
        )

    def get_success_message(self, action: str) -> str:
        return "Tenants retrieved successfully."


@extend_schema(
    tags=[PLATFORM_OWNER_TAG],
    summary="Tenant counts (platform owner)",
    description=(
        "Returns total, active, and inactive tenant counts for dashboard stat cards. "
        "Requires platform.tenants view permission."
    ),
    responses=envelope_responses(
        (status.HTTP_200_OK, "Tenant counts envelope."),
    ),
)
class PlatformTenantCountsView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.tenants", "view")
    ]

    def get(self, request):
        counts = TenantAdministrationService.get_tenant_counts()
        return success_response(data=counts, message="Tenant counts retrieved.")


@extend_schema(
    tags=[PLATFORM_OWNER_TAG],
    summary="Update tenant (platform owner)",
    description=(
        "Partially updates a tenant's limits, plan, status, or enabled state. "
        "Use is_enabled=false to deactivate, is_enabled=true+status=active to reactivate. "
        "Requires platform.tenants edit permission."
    ),
    request=TenantUpdateSerializer,
    responses=envelope_responses(
        (status.HTTP_200_OK, "Updated tenant envelope."),
        (status.HTTP_404_NOT_FOUND, "Tenant not found."),
    ),
)
class PlatformTenantUpdateView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsPlatformFeaturePermission.require("platform.tenants", "view")()]
        return [IsPlatformFeaturePermission.require("platform.tenants", "edit")()]

    def get(self, request, tenant_id):
        from django_tenants.utils import get_public_schema_name, schema_context
        from apps.billing.models import TenantProductSubscription, TenantSubscriptionInvoice
        from apps.billing.serializers.subscription import (
            TenantProductSubscriptionSerializer,
            TenantSubscriptionInvoiceSerializer,
        )
        from apps.tenancy.models import TenantAuditLog
        from apps.tenancy.services.custom_domains import CustomDomainService

        tenant = TenantAdministrationService.get_tenant(tenant_id)
        if tenant is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.TENANT_NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        base = dict(TenantListSerializer(tenant).data)
        with schema_context(get_public_schema_name()):
            subs = TenantProductSubscription.objects.filter(
                tenant=tenant
            ).select_related("package", "software_product")
            invoices = TenantSubscriptionInvoice.objects.filter(
                tenant=tenant
            ).order_by("-created_at")[:10]
            logs = TenantAuditLog.objects.filter(tenant=tenant).order_by("-created_at")[:15]
            base["subscriptions"] = TenantProductSubscriptionSerializer(
                subs, many=True
            ).data
            base["recent_invoices"] = TenantSubscriptionInvoiceSerializer(
                invoices, many=True
            ).data
            base["domain_records"] = CustomDomainService.list_for_tenant(tenant)
            base["recent_activity"] = [
                {
                    "id": str(log.id),
                    "action": log.action,
                    "actor_email": log.actor_email,
                    "target_type": log.target_type,
                    "target_id": log.target_id,
                    "created_at": log.created_at,
                }
                for log in logs
            ]
        # Lightweight tenant usage counts from tenant schema
        usage = {"users": 0, "branches": 0, "products": 0, "orders": 0}
        try:
            with schema_context(tenant.schema_name):
                from apps.branch.models import Branch
                from apps.ecommerce.models import EcommerceOrder
                from apps.inventory.models import Product, Sale
                from apps.tenancy.models import User

                usage = {
                    "users": User.objects.filter(is_active=True, is_deleted=False).count(),
                    "branches": Branch.objects.filter(is_deleted=False).count(),
                    "products": Product.objects.filter(is_deleted=False).count(),
                    "orders": Sale.objects.count() + EcommerceOrder.objects.count(),
                }
        except Exception:
            pass
        base["usage"] = usage
        return success_response(data=base, message="Tenant detail retrieved.")

    def patch(self, request, tenant_id):
        from apps.tenancy.services.audit import TenantAuditService

        serializer = TenantUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        tenant = TenantAdministrationService.update_tenant(
            tenant_id, serializer.validated_data
        )
        if tenant is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.TENANT_NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        TenantAuditService.log(
            request=request,
            action="platform.tenant.updated",
            tenant=tenant,
            target_type="tenant",
            target_id=tenant.id,
            metadata={"fields": sorted(serializer.validated_data.keys())},
        )
        return success_response(
            data=TenantListSerializer(tenant).data,
            message="Tenant updated successfully.",
        )


class PlatformTenantSuspendView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.tenants", "edit")
    ]

    def post(self, request, tenant_id):
        from apps.tenancy.services.audit import TenantAuditService
        from apps.tenancy.services.custom_domains import TraefikCustomDomainSyncService

        tenant = TenantAdministrationService.suspend_tenant(tenant_id)
        if tenant is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.TENANT_NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        TraefikCustomDomainSyncService.sync()
        TenantAuditService.log(
            request=request,
            action="platform.tenant.suspended",
            tenant=tenant,
            target_type="tenant",
            target_id=tenant.id,
            metadata={"reason": str(request.data.get("reason") or "")},
        )
        return success_response(
            data=TenantListSerializer(tenant).data,
            message="Tenant suspended.",
        )


class PlatformTenantActivateView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.tenants", "edit")
    ]

    def post(self, request, tenant_id):
        from apps.tenancy.services.audit import TenantAuditService
        from apps.tenancy.services.custom_domains import TraefikCustomDomainSyncService

        tenant = TenantAdministrationService.activate_tenant(tenant_id)
        if tenant is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.TENANT_NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        TraefikCustomDomainSyncService.sync()
        TenantAuditService.log(
            request=request,
            action="platform.tenant.activated",
            tenant=tenant,
            target_type="tenant",
            target_id=tenant.id,
        )
        return success_response(
            data=TenantListSerializer(tenant).data,
            message="Tenant activated.",
        )


class PlatformTenantReadOnlyView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.tenants", "edit")
    ]

    def post(self, request, tenant_id):
        from apps.tenancy.services.audit import TenantAuditService

        raw_flag = request.data.get("is_read_only")
        if not isinstance(raw_flag, bool):
            return error_response(
                message="is_read_only must be a boolean.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        tenant = TenantAdministrationService.set_tenant_read_only(tenant_id, raw_flag)
        if tenant is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.TENANT_NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        TenantAuditService.log(
            request=request,
            action=(
                "platform.tenant.read_only_enabled"
                if tenant.is_read_only
                else "platform.tenant.read_only_disabled"
            ),
            tenant=tenant,
            target_type="tenant",
            target_id=tenant.id,
            metadata={"is_read_only": tenant.is_read_only},
        )
        return success_response(
            data=TenantListSerializer(tenant).data,
            message=(
                "Tenant switched to read-only mode."
                if tenant.is_read_only
                else "Tenant read-only mode disabled."
            ),
        )


class PlatformTenantDomainsView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsPlatformFeaturePermission.require("platform.tenants", "view")()]
        return [IsPlatformFeaturePermission.require("platform.tenants", "edit")()]

    def get(self, request, tenant_id):
        from apps.tenancy.services.custom_domains import CustomDomainService

        tenant = TenantAdministrationService.get_tenant(tenant_id)
        if tenant is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.TENANT_NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        return success_response(
            data={"items": CustomDomainService.list_for_tenant(tenant)},
            message="Tenant domains retrieved.",
        )

    def post(self, request, tenant_id):
        from apps.tenancy.services.audit import TenantAuditService
        from apps.tenancy.services.custom_domains import CustomDomainService

        tenant = TenantAdministrationService.get_tenant(tenant_id)
        if tenant is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.TENANT_NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        domain = str(request.data.get("domain") or "").strip()
        try:
            dom = CustomDomainService.add_custom_domain(
                tenant, domain, bypass_policy=True
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        TenantAuditService.log(
            request=request,
            action="platform.tenant.domain_added",
            tenant=tenant,
            target_type="domain",
            target_id=dom.id,
            metadata={"domain": dom.domain},
        )
        return success_response(
            data=CustomDomainService.serialize(dom),
            message="Domain added.",
            http_status=status.HTTP_201_CREATED,
        )


class PlatformTenantDomainDetailView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.tenants", "edit")
    ]

    def delete(self, request, tenant_id, domain_id):
        from apps.tenancy.services.custom_domains import CustomDomainService

        tenant = TenantAdministrationService.get_tenant(tenant_id)
        if tenant is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.TENANT_NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        try:
            CustomDomainService.remove_domain(tenant, domain_id)
        except LookupError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data={}, message="Domain removed.")


class PlatformTenantDomainVerifyView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.tenants", "edit")
    ]

    def post(self, request, tenant_id, domain_id):
        from apps.tenancy.services.custom_domains import CustomDomainService

        tenant = TenantAdministrationService.get_tenant(tenant_id)
        if tenant is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.TENANT_NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        force = bool(request.data.get("force", False))
        try:
            dom, verified, detail = CustomDomainService.verify_domain(
                tenant, domain_id, force_verify=force
            )
        except LookupError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        return success_response(
            data={
                "domain": CustomDomainService.serialize(dom),
                "verified": verified,
                "detail": detail,
            },
            message=detail,
        )


@extend_schema(
    methods=["POST"],
    tags=[PLATFORM_OWNER_TAG],
    summary="Upload tenant company logo (platform owner)",
    description=(
        "Uploads a company logo image for a tenant. Requires platform.tenants edit "
        "permission and a multipart form with a 'file' field."
    ),
    responses=envelope_responses(
        (status.HTTP_200_OK, "Logo uploaded."),
        (status.HTTP_404_NOT_FOUND, "Tenant not found."),
    ),
)
@extend_schema(
    methods=["DELETE"],
    tags=[PLATFORM_OWNER_TAG],
    summary="Remove tenant company logo (platform owner)",
    description=(
        "Removes a tenant's company logo. Requires platform.tenants edit permission."
    ),
    responses=envelope_responses(
        (status.HTTP_200_OK, "Logo removed."),
        (status.HTTP_404_NOT_FOUND, "Tenant not found."),
    ),
)
class PlatformTenantLogoView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.tenants", "edit")
    ]
    parser_classes = [MultiPartParser]

    def post(self, request, tenant_id):
        tenant = TenantAdministrationService.get_tenant(tenant_id)
        if tenant is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.TENANT_NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        uploaded_file = request.FILES.get("file")
        if not uploaded_file:
            return error_response(
                message="No file provided.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        relation = AssetAttachmentService.attach_image(
            file=uploaded_file,
            parent=tenant,
            role=TENANT_COMPANY_LOGO_ROLE,
            field_name=TENANT_COMPANY_LOGO_FIELD,
        )
        return success_response(
            data={"logo": serialize_asset_summary(relation.asset)},
            message="Company logo uploaded.",
        )

    def delete(self, request, tenant_id):
        tenant = TenantAdministrationService.get_tenant(tenant_id)
        if tenant is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.TENANT_NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        AssetAttachmentService.remove_primary(
            parent=tenant,
            role=TENANT_COMPANY_LOGO_ROLE,
            field_name=TENANT_COMPANY_LOGO_FIELD,
        )
        return success_response(data={}, message="Company logo removed.")


@extend_schema(
    methods=["GET"],
    tags=[PLATFORM_OWNER_TAG],
    summary="Read tenant feature overrides (platform owner)",
    description=(
        "Returns per-tenant feature override map. Requires platform.tenants view "
        "permission."
    ),
    responses=envelope_responses(
        (status.HTTP_200_OK, "Tenant feature overrides envelope."),
        (status.HTTP_404_NOT_FOUND, "Tenant not found."),
    ),
)
@extend_schema(
    methods=["PATCH"],
    tags=[PLATFORM_OWNER_TAG],
    summary="Update tenant feature overrides (platform owner)",
    description=(
        "Patches per-tenant feature overrides. Requires platform.tenants edit "
        "permission and a features object in the request body."
    ),
    request={
        "application/json": {
            "type": "object",
            "properties": {
                "features": {
                    "type": "object",
                    "additionalProperties": {"type": "boolean"},
                }
            },
            "required": ["features"],
        }
    },
    responses=envelope_responses(
        (status.HTTP_200_OK, "Updated tenant feature overrides envelope."),
        (status.HTTP_400_BAD_REQUEST, "Validation error."),
        (status.HTTP_404_NOT_FOUND, "Tenant not found."),
    ),
)
class PlatformTenantFeatureOverrideView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.tenants", "edit")
    ]

    def get_permissions(self):
        if self.request.method == "GET":
            return [IsPlatformFeaturePermission.require("platform.tenants", "view")()]
        return [perm() for perm in self.permission_classes]

    @staticmethod
    def _build_feature_snapshot(tenant, overrides: dict, platform_flags: dict) -> dict:
        from django_tenants.utils import get_public_schema_name, schema_context
        from apps.billing.services.features import resolve_tenant_feature_keys
        from apps.billing.services.limits_sync import get_effective_feature_keys
        from apps.tenancy.models import Feature

        package_features = sorted(get_effective_feature_keys(tenant))
        effective_features = sorted(resolve_tenant_feature_keys(tenant))
        with schema_context(get_public_schema_name()):
            globally_disabled = sorted(
                Feature.objects.filter(is_enabled=False).values_list("key", flat=True)
            )
        return {
            "features": overrides,
            "overrides": overrides,
            "package_features": package_features,
            "effective_features": effective_features,
            "globally_disabled_features": globally_disabled,
            "plan": tenant.plan,
            "platform_flags": platform_flags,
        }

    def get(self, request, tenant_id):
        tenant = TenantAdministrationService.get_tenant(tenant_id)
        if tenant is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.TENANT_NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        features = TenantAdministrationService.get_tenant_feature_overrides(tenant_id)
        platform_flags = TenantAdministrationService.get_tenant_platform_flags(
            tenant_id
        )
        return success_response(
            data=self._build_feature_snapshot(tenant, features or {}, platform_flags or {}),
            message="Tenant feature overrides retrieved.",
        )

    def patch(self, request, tenant_id):
        overrides = request.data.get("features")
        if not isinstance(overrides, dict):
            return error_response(
                message="features object is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        platform_flags = request.data.get("platform_flags")
        if platform_flags is not None and not isinstance(platform_flags, dict):
            return error_response(
                message="platform_flags must be an object when provided.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            result = TenantAdministrationService.patch_tenant_feature_overrides_for_admin(
                tenant_id,
                overrides,
                platform_flags=platform_flags,
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        if result is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.TENANT_NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        merged, flags = result
        tenant = TenantAdministrationService.get_tenant(tenant_id)
        from apps.tenancy.services.audit import TenantAuditService

        TenantAuditService.log(
            request=request,
            action="platform.tenant.features_updated",
            tenant=tenant,
            target_type="tenant",
            target_id=tenant_id,
            metadata={"keys": sorted(overrides.keys())},
        )
        return success_response(
            data=self._build_feature_snapshot(tenant, merged, flags),
            message="Tenant feature overrides updated.",
        )
