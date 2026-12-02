"""Public tenant landing page endpoint."""

from django_tenants.utils import get_public_schema_name
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.tenancy.openapi import PUBLIC_TENANCY_TAG
from apps.tenancy.services.landing import TenantLandingService
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode


def _resolve_request_tenant(request):
    tenant = getattr(request, "tenant", None)
    if tenant is None or tenant.schema_name == get_public_schema_name():
        return None
    return tenant


@extend_schema(
    tags=[PUBLIC_TENANCY_TAG],
    summary="Read public tenant landing page",
    description=(
        "Returns branding and customizable landing content for the tenant resolved "
        "from the request host (subdomain or custom domain). Unauthenticated. Returns "
        "404 when no tenant context exists (marketing apex host). Returns 403 when "
        "landing is disabled or the tenant is not entry-eligible."
    ),
    responses={
        status.HTTP_200_OK: OpenApiResponse(
            description="Public landing page envelope."
        ),
        status.HTTP_403_FORBIDDEN: OpenApiResponse(
            description="Landing not available."
        ),
        status.HTTP_404_NOT_FOUND: OpenApiResponse(description="No tenant context."),
    },
    auth=[],
)
class PublicTenantLandingView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        tenant = _resolve_request_tenant(request)
        if tenant is None:
            return error_response(
                message="No tenant context.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        if not TenantLandingService.landing_page_enabled(tenant):
            return error_response(
                message="Public landing page is not available for this tenant.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        return success_response(
            data=TenantLandingService.get_public_payload(tenant),
            message="Public landing page retrieved.",
        )
