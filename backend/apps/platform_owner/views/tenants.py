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
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.tenants", "edit")
    ]

    def patch(self, request, tenant_id):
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
        return success_response(
            data=TenantListSerializer(tenant).data,
            message="Tenant updated successfully.",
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

    def get(self, request, tenant_id):
        features = TenantAdministrationService.get_tenant_feature_overrides(tenant_id)
        if features is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.TENANT_NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        platform_flags = TenantAdministrationService.get_tenant_platform_flags(
            tenant_id
        )
        return success_response(
            data={"features": features, "platform_flags": platform_flags},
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
        result = TenantAdministrationService.patch_tenant_feature_overrides_for_admin(
            tenant_id,
            overrides,
            platform_flags=platform_flags,
        )
        if result is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.TENANT_NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        merged, flags = result
        return success_response(
            data={"features": merged, "platform_flags": flags},
            message="Tenant feature overrides updated.",
        )
