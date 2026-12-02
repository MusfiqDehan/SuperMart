"""Tenant landing page settings endpoints."""

from django_tenants.utils import get_public_schema_name
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.views import APIView

from apps.access.permissions import HasFeaturePermission
from apps.tenancy.openapi import TENANT_TENANCY_TAG
from apps.tenancy.serializers.landing import (
    TenantLandingPageSerializer,
    TenantLandingSettingsSerializer,
)
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.services.asset_attachment import (
    AssetAttachmentError,
    AssetAttachmentService,
    TENANT_LANDING_HERO_FIELD,
    TENANT_LANDING_HERO_ROLE,
    serialize_asset_summary,
)


def _resolve_request_tenant(request):
    tenant = getattr(request, "tenant", None)
    if tenant is None or tenant.schema_name == get_public_schema_name():
        return None
    return tenant


def _landing_not_enabled_response():
    return error_response(
        message="Public landing page is not enabled for this tenant.",
        error_code=str(ErrorCode.PERMISSION_DENIED),
        http_status=status.HTTP_403_FORBIDDEN,
    )


@extend_schema(
    tags=[TENANT_TENANCY_TAG],
    summary="Read tenant landing page settings",
    description=(
        "Returns landing page customization for the resolved tenant, including "
        "whether the platform has enabled the public landing feature. Requires "
        "website_settings view permission."
    ),
    responses={
        status.HTTP_200_OK: OpenApiResponse(description="Landing settings envelope."),
    },
)
class TenantLandingSettingsView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [HasFeaturePermission.require("website_settings", "view")()]
        return [HasFeaturePermission.require("website_settings", "edit")()]

    def get(self, request):
        tenant = _resolve_request_tenant(request)
        if tenant is None:
            return error_response(
                message="Tenant context is required.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        return success_response(
            data=TenantLandingSettingsSerializer(tenant).data,
            message="Landing settings retrieved.",
        )

    @extend_schema(
        tags=[TENANT_TENANCY_TAG],
        summary="Update tenant landing page settings",
        description=(
            "Updates customizable landing page content stored in tenant metadata. "
            "Requires website_settings edit permission and platform landing enablement."
        ),
        request=TenantLandingPageSerializer,
        responses={
            status.HTTP_200_OK: OpenApiResponse(
                description="Updated landing settings envelope."
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Landing not enabled by platform."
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
        if not tenant.landing_page_enabled:
            return _landing_not_enabled_response()
        serializer = TenantLandingPageSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        current = TenantLandingSettingsSerializer(tenant).data["landing_page"]
        merged = {**current, **serializer.validated_data}
        page_serializer = TenantLandingPageSerializer(data=merged)
        page_serializer.is_valid(raise_exception=True)
        settings_serializer = TenantLandingSettingsSerializer()
        data = settings_serializer.update(
            tenant, {"landing_page": page_serializer.validated_data}
        )
        return success_response(data=data, message="Landing settings updated.")


@extend_schema(
    tags=[TENANT_TENANCY_TAG],
    summary="Upload or replace tenant landing hero image",
    description=(
        "Uploads or replaces the tenant landing hero image. Requires website_settings "
        "edit permission and platform landing enablement."
    ),
    request={
        "multipart/form-data": {
            "type": "object",
            "properties": {"file": {"type": "string", "format": "binary"}},
            "required": ["file"],
        }
    },
    responses={
        status.HTTP_200_OK: OpenApiResponse(description="Hero image updated envelope."),
    },
)
class TenantLandingHeroView(APIView):
    permission_classes = [HasFeaturePermission.require("website_settings", "edit")]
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
        if not tenant.landing_page_enabled:
            return _landing_not_enabled_response()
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
                role=TENANT_LANDING_HERO_ROLE,
                field_name=TENANT_LANDING_HERO_FIELD,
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
                "hero_image": serialize_asset_summary(tenant.get_landing_hero_asset())
            },
            message="Landing hero image updated.",
        )

    @extend_schema(
        tags=[TENANT_TENANCY_TAG],
        summary="Remove tenant landing hero image",
        description=(
            "Removes the tenant landing hero image. Requires website_settings edit "
            "permission and platform landing enablement."
        ),
        responses={
            status.HTTP_200_OK: OpenApiResponse(
                description="Hero image removed envelope."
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
        if not tenant.landing_page_enabled:
            return _landing_not_enabled_response()
        AssetAttachmentService.remove_primary(
            parent=tenant,
            role=TENANT_LANDING_HERO_ROLE,
            field_name=TENANT_LANDING_HERO_FIELD,
            actor=request.user,
        )
        return success_response(data={}, message="Landing hero image removed.")
