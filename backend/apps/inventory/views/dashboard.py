"""Inventory dashboard views."""

from uuid import UUID

from django.db import connection
from rest_framework import status
from rest_framework.views import APIView

from apps.access.permissions import HasFeaturePermission
from apps.inventory.openapi import INVENTORY_TENANT_TAG, document_inventory_get_api_view
from apps.inventory.openapi_schemas import (
    DashboardLowStockItemSerializer,
    DashboardPendingActionsSerializer,
    DashboardSalesInsightsSerializer,
    DashboardSummarySerializer,
)
from apps.inventory.services.dashboard import DashboardService
from shared.cache.helpers import (
    STATS_TTL,
    get_cached_value,
    stats_key,
    stats_scope_token,
)
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.tenancy.helpers import resolve_branch_filter_id


def _cached_dashboard(view_name: str, user, scope_suffix, factory):
    """Serve a dashboard aggregate from the shared stats cache.

    These endpoints recomputed full-table aggregates on every request (and the
    dashboard fires several at once, per user, per page view). The cache helpers
    already existed but had no call sites. The scope token keys on the user's branch
    access, so a branch manager can never be served a tenant admin's totals.
    """
    key = stats_key(
        connection.schema_name,
        view_name,
        f"{stats_scope_token(user)}:{scope_suffix}",
    )
    return get_cached_value(key, STATS_TTL, factory)


def _parse_uuid(value):
    if value in (None, "", "all"):
        return None
    try:
        return UUID(str(value))
    except (TypeError, ValueError):
        return "invalid"


@document_inventory_get_api_view(
    tags=[INVENTORY_TENANT_TAG],
    summary="Dashboard summary",
    description=(
        "Aggregated inventory metrics. Query scope=business|branch|warehouse "
        "with optional branch and warehouse filters. Branch-assigned users are "
        "limited to their branch scope; tenant admin may filter with ?branch=."
    ),
    response_serializer=DashboardSummarySerializer,
)
class DashboardSummaryView(APIView):
    permission_classes = [HasFeaturePermission.require("dashboard", "view")]

    def get(self, request):
        scope = request.query_params.get("scope", "business")
        branch_filter = resolve_branch_filter_id(
            request.user, request.query_params.get("branch")
        )
        branch_id = _parse_uuid(branch_filter)
        warehouse_id = _parse_uuid(request.query_params.get("warehouse"))
        if branch_id == "invalid" or warehouse_id == "invalid":
            return error_response(
                message="Invalid branch or warehouse UUID.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        data = _cached_dashboard(
            "summary",
            request.user,
            f"{scope}:{branch_id}:{warehouse_id}",
            lambda: DashboardService.summary(
                user=request.user,
                scope=scope,
                branch_id=branch_id if branch_id != "invalid" else None,
                warehouse_id=warehouse_id if warehouse_id != "invalid" else None,
                branch_filter_id=branch_filter,
            ),
        )
        return success_response(data=data, message="Dashboard summary retrieved.")


@document_inventory_get_api_view(
    tags=[INVENTORY_TENANT_TAG],
    summary="Dashboard low stock",
    description=(
        "Low-stock items with optional branch and warehouse filters. "
        "Branch-assigned users see only their branch scope."
    ),
    response_serializer=DashboardLowStockItemSerializer,
    many=True,
)
class DashboardLowStockView(APIView):
    permission_classes = [HasFeaturePermission.require("dashboard", "view")]

    def get(self, request):
        branch_filter = resolve_branch_filter_id(
            request.user, request.query_params.get("branch")
        )
        branch_id = _parse_uuid(branch_filter)
        warehouse_id = _parse_uuid(request.query_params.get("warehouse"))
        if branch_id == "invalid":
            return error_response(
                message="Invalid branch UUID.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        data = _cached_dashboard(
            "low_stock",
            request.user,
            f"{branch_id}:{warehouse_id}",
            lambda: DashboardService.low_stock(
                user=request.user,
                branch_id=branch_id if branch_id != "invalid" else None,
                warehouse_id=warehouse_id if warehouse_id != "invalid" else None,
                branch_filter_id=branch_filter,
            ),
        )
        return success_response(data=data, message="Low stock items retrieved.")


@document_inventory_get_api_view(
    tags=[INVENTORY_TENANT_TAG],
    summary="Dashboard pending actions",
    description=(
        "Counts of pending transfers, requests, and purchase orders. "
        "Branch-assigned users see counts for their branch scope only."
    ),
    response_serializer=DashboardPendingActionsSerializer,
)
class DashboardPendingActionsView(APIView):
    permission_classes = [HasFeaturePermission.require("dashboard", "view")]

    def get(self, request):
        branch_filter = resolve_branch_filter_id(
            request.user, request.query_params.get("branch")
        )
        branch_id = _parse_uuid(branch_filter)
        if branch_id == "invalid":
            return error_response(
                message="Invalid branch UUID.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        data = _cached_dashboard(
            "pending_actions",
            request.user,
            str(branch_id),
            lambda: DashboardService.pending_actions(
                user=request.user,
                branch_id=branch_id if branch_id != "invalid" else None,
                branch_filter_id=branch_filter,
            ),
        )
        return success_response(data=data, message="Pending actions retrieved.")


@document_inventory_get_api_view(
    tags=[INVENTORY_TENANT_TAG],
    summary="Dashboard POS sales insights",
    description=(
        "Aggregates completed POS sales for dashboard widgets: overview KPIs, "
        "recent sales, top-selling products, and monthly sales trend. "
        "Branch-assigned users are scoped to their branch; tenant admin may "
        "filter with ?branch=. Optional ?limit= controls list sizes (max 50)."
    ),
    response_serializer=DashboardSalesInsightsSerializer,
)
class DashboardSalesView(APIView):
    permission_classes = [HasFeaturePermission.require("dashboard", "view")]

    def get(self, request):
        branch_filter = resolve_branch_filter_id(
            request.user, request.query_params.get("branch")
        )
        branch_id = _parse_uuid(branch_filter)
        if branch_id == "invalid":
            return error_response(
                message="Invalid branch UUID.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            limit = min(int(request.query_params.get("limit", 10)), 50)
        except (TypeError, ValueError):
            return error_response(
                message="Invalid limit.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        data = _cached_dashboard(
            "sales_insights",
            request.user,
            f"{branch_id}:{limit}",
            lambda: DashboardService.sales_insights(
                user=request.user,
                branch_filter_id=branch_filter,
                limit=limit,
            ),
        )
        return success_response(
            data=data,
            message="Dashboard sales insights retrieved.",
        )
