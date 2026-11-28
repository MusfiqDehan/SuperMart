"""POS today's sales summary view."""

from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.permissions import HasFeaturePermission
from apps.inventory.openapi import POS_TENANT_TAG, document_inventory_get_api_view
from apps.inventory.serializers.pos_today_summary import PosTodaySummarySerializer
from apps.inventory.services.pos_today_summary import PosTodaySummaryService
from apps.inventory.views.cash_register import _branch_from_param
from apps.inventory.views.pos import _branch_access_response
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode


@document_inventory_get_api_view(
    tags=[POS_TENANT_TAG],
    summary="Get today's POS sales summary",
    description=(
        "Returns today's completed sale totals for a branch: total sales, "
        "transaction count, items sold, and average order value. Requires pos "
        "view permission and branch query param."
    ),
    response_serializer=PosTodaySummarySerializer,
)
class POSTodaySummaryView(APIView):
    permission_classes = [HasFeaturePermission.require("pos", "view")]

    def get(self, request: Request) -> Response:
        branch_id = request.query_params.get("branch")
        if not branch_id:
            return error_response(
                message="branch query param is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        denied = _branch_access_response(request.user, branch_id)
        if denied is not None:
            return denied
        branch = _branch_from_param(branch_id)
        data = PosTodaySummaryService.get_summary(branch=branch, user=request.user)
        return success_response(data=data, message="Today's sales summary retrieved.")
