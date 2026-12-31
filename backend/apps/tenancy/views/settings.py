"""Tenant branding settings endpoints."""

from django_tenants.utils import get_public_schema_name
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.access.permissions import (
    HasAnyFeaturePermission,
    HasFeaturePermission,
)
from apps.access.services.permissions import user_can
from apps.tenancy.openapi import TENANT_TENANCY_TAG
from apps.tenancy.serializers.branding import TenantBrandingSerializer
from apps.tenancy.services.features import tenant_has_feature
from drf_spectacular.utils import OpenApiResponse, extend_schema
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.services.asset_attachment import (
    AssetAttachmentError,
    AssetAttachmentService,
    TENANT_COMPANY_LOGO_FIELD,
    TENANT_COMPANY_LOGO_ROLE,
    serialize_asset_summary,
)


def _resolve_request_tenant(request):
    tenant = getattr(request, "tenant", None)
    if tenant is None or tenant.schema_name == get_public_schema_name():
        return None
    return tenant


@extend_schema(
    tags=[TENANT_TENANCY_TAG],
    summary="Read current tenant branding settings",
    description=(
        "Returns branding settings for the resolved tenant, including company display "
        "metadata and theme colors. Authenticated tenant users may read; updates "
        "require CanManageTenantBranding."
    ),
    responses={
        status.HTTP_200_OK: OpenApiResponse(description="Tenant branding envelope."),
    },
)
class TenantBrandingView(APIView):
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_permissions(self):
        if self.request.method in ("PATCH", "PUT"):
            return [
                IsAuthenticated(),
                HasAnyFeaturePermission.require(
                    "custom_store_name", "custom_theme_color", level="edit"
                )(),
            ]
        return [IsAuthenticated()]

    def get(self, request):
        tenant = _resolve_request_tenant(request)
        if tenant is None:
            return error_response(
                message="Tenant context is required.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        return success_response(
            data=TenantBrandingSerializer(tenant).data,
            message="Tenant branding retrieved.",
        )

    @extend_schema(
        tags=[TENANT_TENANCY_TAG],
        summary="Update current tenant branding colors",
        description=(
            "Partially updates tenant branding colors (primary_color, secondary_color). "
            "Requires CanManageTenantBranding permission."
        ),
        request=TenantBrandingSerializer,
        responses={
            status.HTTP_200_OK: OpenApiResponse(
                description="Updated tenant branding envelope."
            ),
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description="Validation error."
            ),
        },
    )
    def patch(self, request):
        tenant = _resolve_request_tenant(request)
        if tenant is None:
            return error_response(
                message="Tenant context is required.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        payload = request.data if isinstance(request.data, dict) else {}
        if "name" in payload and not user_can(request.user, "custom_store_name", "edit"):
            return error_response(
                message="Custom store name is not enabled for your plan or role.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        color_fields = {"primary_color", "secondary_color", "reset_colors"}
        if color_fields.intersection(payload.keys()) and not user_can(
            request.user, "custom_theme_color", "edit"
        ):
            return error_response(
                message="Custom brand theme color is not enabled for your plan or role.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        if "app_releases" in payload and not tenant_has_feature(
            tenant, "pwa_installable"
        ):
            return error_response(
                message="Standalone app releases require the Installable Cross-Platform PWA feature.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        serializer = TenantBrandingSerializer(
            tenant, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(
            data=serializer.data,
            message="Tenant branding updated.",
        )


@extend_schema(
    tags=[TENANT_TENANCY_TAG],
    summary="Upload or replace current tenant company logo",
    description=(
        "Uploads or replaces the tenant company logo using multipart form data. "
        "Requires CanManageTenantBranding permission."
    ),
    request={
        "multipart/form-data": {
            "type": "object",
            "properties": {"file": {"type": "string", "format": "binary"}},
            "required": ["file"],
        }
    },
    responses={
        status.HTTP_200_OK: OpenApiResponse(
            description="Company logo updated envelope."
        ),
    },
)
class TenantCompanyLogoView(APIView):
    permission_classes = [
        IsAuthenticated,
        HasFeaturePermission.require("custom_logo", "edit"),
    ]
    parser_classes = [MultiPartParser, FormParser]

    def put(self, request):
        return self._upload(request)

    def patch(self, request):
        return self._upload(request)

    def _upload(self, request):
        tenant = _resolve_request_tenant(request)
        if tenant is None:
            return error_response(
                message="Tenant context is required.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        uploaded_file = request.FILES.get("file")
        if uploaded_file is None:
            return error_response(
                message="No file uploaded.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            AssetAttachmentService.attach_image(
                file=uploaded_file,
                parent=tenant,
                role=TENANT_COMPANY_LOGO_ROLE,
                field_name=TENANT_COMPANY_LOGO_FIELD,
                actor=request.user,
            )
        except AssetAttachmentError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data={
                "company_logo": serialize_asset_summary(tenant.get_company_logo_asset())
            },
            message="Company logo updated.",
        )

    @extend_schema(
        tags=[TENANT_TENANCY_TAG],
        summary="Remove current tenant company logo",
        description=(
            "Removes the current tenant company logo attachment. Requires "
            "CanManageTenantBranding permission."
        ),
        responses={
            status.HTTP_200_OK: OpenApiResponse(
                description="Company logo removed envelope."
            ),
        },
    )
    def delete(self, request):
        tenant = _resolve_request_tenant(request)
        if tenant is None:
            return error_response(
                message="Tenant context is required.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        AssetAttachmentService.remove_primary(
            parent=tenant,
            role=TENANT_COMPANY_LOGO_ROLE,
            field_name=TENANT_COMPANY_LOGO_FIELD,
            actor=request.user,
        )
        return success_response(
            data={},
            message="Company logo removed.",
        )
