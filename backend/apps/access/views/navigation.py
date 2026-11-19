"""The navigation endpoint.

The client used to re-derive which menu entries and routes a user could reach
from `access/me` plus a static tree, which is where every nav/RBAC drift came
from. This endpoint answers the question server-side: it returns the nav already
filtered by the user's permissions and the tenant's package, so a section the
caller may not use is absent rather than rendered and then denied.
"""

from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.openapi import TENANT_ACCESS_TAG
from apps.access.services.navigation import build_tenant_navigation
from shared.openapi import envelope_responses
from shared.responses import success_response


@extend_schema(
    tags=[TENANT_ACCESS_TAG],
    summary="Get the caller's navigation",
    description=(
        "Returns the navigation tree already filtered to what the caller may use, "
        "plus the path -> (feature key, level) map the client route guard needs. "
        "Filtering is fail-closed: anything the server does not affirm is absent, "
        "and branches that end up empty are omitted rather than rendered empty. "
        "The tenant's billing package is applied here exactly as the API applies "
        "it, including for tenant admins."
    ),
    responses=envelope_responses(
        (status.HTTP_200_OK, "Navigation envelope."),
    ),
)
class TenantNavigationView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        tenant = getattr(request, "tenant", None) or getattr(request.user, "tenant", None)
        return success_response(
            data=build_tenant_navigation(request.user, tenant),
            message="Navigation retrieved.",
        )
