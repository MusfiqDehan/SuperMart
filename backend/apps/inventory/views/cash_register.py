"""POS cash register views."""

from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.permissions import HasFeaturePermission
from apps.branch.models import Branch
from apps.inventory.openapi import (
    POS_TENANT_TAG,
    document_inventory_get_api_view,
    document_inventory_post_api_view,
)
from apps.inventory.serializers.cash_register import (
    CashRegisterMovementRequestSerializer,
    CashRegisterOpenSerializer,
    CashRegisterStatusSerializer,
)
from apps.inventory.services.cash_register import CashRegisterService
from apps.inventory.views.pos import _branch_access_response
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.responses.exceptions import DomainAPIException


def _branch_from_param(branch_id: str) -> Branch:
    branch = Branch.objects.filter(pk=branch_id).first()
    if branch is None:
        raise DomainAPIException(
            error_code=ErrorCode.NOT_FOUND,
            user_message="Branch not found.",
            status_code=404,
        )
    return branch


@document_inventory_get_api_view(
    tags=[POS_TENANT_TAG],
    summary="Get cash register status",
    description=(
        "Returns branch cash drawer balance, open state, today's cash sales total, "
        "and recent movements. Requires pos view permission and branch query param."
    ),
    response_serializer=CashRegisterStatusSerializer,
)
class POSCashRegisterStatusView(APIView):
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
        data = CashRegisterService.get_status(branch=branch)
        return success_response(data=data, message="Cash register status retrieved.")


@document_inventory_post_api_view(
    tags=[POS_TENANT_TAG],
    summary="Open cash register shift",
    description=(
        "Opens the branch cash register with an opening float and sets the drawer "
        "balance. Requires pos edit permission."
    ),
    request_serializer=CashRegisterOpenSerializer,
    response_serializer=CashRegisterStatusSerializer,
)
class POSCashRegisterOpenView(APIView):
    permission_classes = [HasFeaturePermission.require("pos", "edit")]

    def post(self, request: Request) -> Response:
        serializer = CashRegisterOpenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        branch_id = str(serializer.validated_data["branch"])
        denied = _branch_access_response(request.user, branch_id)
        if denied is not None:
            return denied
        branch = _branch_from_param(branch_id)
        try:
            data = CashRegisterService.open_shift(
                branch=branch,
                opening_float=serializer.validated_data["opening_float"],
                user=request.user,
            )
        except DomainAPIException as exc:
            return error_response(
                message=exc.user_message,
                error_code=str(exc.error_code),
                http_status=exc.status_code,
            )
        return success_response(data=data, message="Cash register opened.")


@document_inventory_post_api_view(
    tags=[POS_TENANT_TAG],
    summary="Record cash register movement",
    description=(
        "Records manual cash in or cash out against the branch drawer. Requires "
        "an open register and pos edit permission."
    ),
    request_serializer=CashRegisterMovementRequestSerializer,
    response_serializer=CashRegisterStatusSerializer,
)
class POSCashRegisterMovementView(APIView):
    permission_classes = [HasFeaturePermission.require("pos", "edit")]

    def post(self, request: Request) -> Response:
        serializer = CashRegisterMovementRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        branch_id = str(serializer.validated_data["branch"])
        denied = _branch_access_response(request.user, branch_id)
        if denied is not None:
            return denied
        branch = _branch_from_param(branch_id)
        try:
            data = CashRegisterService.record_manual_movement(
                branch=branch,
                movement_type=serializer.validated_data["movement_type"],
                amount=serializer.validated_data["amount"],
                note=serializer.validated_data.get("note", ""),
                user=request.user,
            )
        except DomainAPIException as exc:
            return error_response(
                message=exc.user_message,
                error_code=str(exc.error_code),
                http_status=exc.status_code,
            )
        return success_response(data=data, message="Cash movement recorded.")
