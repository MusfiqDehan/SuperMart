"""Stock operation views."""

from django.db.models import Q
from rest_framework import status
from rest_framework.views import APIView

from uuid import UUID

from apps.access.permissions import HasFeaturePermission
from apps.inventory.models import (
    StockAdjustment,
    StockLevel,
    StockMovement,
    StockRequest,
    StockTransfer,
)
from apps.inventory.openapi import (
    INVENTORY_TENANT_TAG,
    document_crud_view,
    document_inventory_get_api_view,
)
from apps.inventory.openapi_schemas import ReplenishmentOptionSerializer
from apps.inventory.serializers.stock import (
    StockAdjustmentSerializer,
    StockLevelSerializer,
    StockMovementSerializer,
    StockRequestSerializer,
    StockTransferSerializer,
)
from apps.inventory.services.dashboard import DashboardService
from apps.inventory.services.transfer import TransferService
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.tenancy.helpers import (
    apply_warehouse_scope,
    assert_user_branch_access,
    assert_user_location_access,
    assert_user_warehouse_access,
    get_user_branch_scope_ids,
    get_user_location_scope_ids,
    scope_queryset_by_branch_access,
)
from shared.responses.exceptions import DomainAPIException
from shared.views import ModelCRUDView


class BranchScopedInventoryView(ModelCRUDView):
    permission_classes = [HasFeaturePermission.require("inventory", "view")]
    branch_field = "branch_id"
    feature_key = "inventory"

    def get_permissions(self):
        if self.request.method == "POST":
            return [HasFeaturePermission.require(self.feature_key, "edit")()]
        return super().get_permissions()

    def get_queryset(self):
        qs = super().get_queryset()
        branch_filter = self.request.query_params.get("branch")
        scope_ids = get_user_branch_scope_ids(self.request.user)
        if scope_ids is not None and branch_filter not in (None, "", "all"):
            try:
                filter_uuid = UUID(str(branch_filter))
            except (TypeError, ValueError):
                return qs.none()
            if filter_uuid not in scope_ids:
                return qs.none()
        return scope_queryset_by_branch_access(
            qs,
            self.request.user,
            branch_field=self.branch_field,
            branch_filter_id=branch_filter,
        )


class BranchScopedDetailView(BranchScopedInventoryView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [HasFeaturePermission.require(self.feature_key, "view")()]
        return [HasFeaturePermission.require(self.feature_key, "edit")()]


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "GET": {
            "summary": "List stock levels",
            "description": (
                "Lists stock levels per branch or warehouse. "
                "Tenant admin sees all branches; optional ?branch= filters."
            ),
        },
        "POST": {
            "summary": "Initialize stock level",
            "description": "Creates or initializes a stock level record.",
        },
    },
)
class StockLevelListCreateView(BranchScopedInventoryView):
    queryset = StockLevel.objects.select_related(
        "product", "variant", "branch", "warehouse"
    ).order_by("-updated_at")
    serializer_class = StockLevelSerializer


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "GET": {
            "summary": "Retrieve stock level",
            "description": "Returns a stock level.",
        },
        "PATCH": {
            "summary": "Update stock level",
            "description": "Updates alert thresholds.",
        },
        "DELETE": {
            "summary": "Delete stock level",
            "description": "Soft-deletes a stock level.",
        },
    },
)
class StockLevelDetailView(BranchScopedDetailView):
    queryset = StockLevel.objects.select_related(
        "product", "variant", "branch", "warehouse"
    )
    serializer_class = StockLevelSerializer


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "GET": {
            "summary": "List stock adjustments",
            "description": "Lists stock adjustments with optional ?branch= filter.",
        },
        "POST": {
            "summary": "Create stock adjustment",
            "description": "Adjusts stock via StockService.",
        },
    },
)
class StockAdjustmentListCreateView(BranchScopedInventoryView):
    feature_key = "stock_adjustment"
    permission_classes = [HasFeaturePermission.require("stock_adjustment", "view")]
    queryset = StockAdjustment.objects.select_related(
        "product", "variant", "branch", "warehouse", "responsible_person"
    ).order_by("-created_at")
    serializer_class = StockAdjustmentSerializer


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "GET": {
            "summary": "Retrieve adjustment",
            "description": "Returns an adjustment.",
        },
    },
)
class StockAdjustmentDetailView(BranchScopedDetailView):
    feature_key = "stock_adjustment"
    permission_classes = [HasFeaturePermission.require("stock_adjustment", "view")]
    queryset = StockAdjustment.objects.select_related(
        "product", "variant", "branch", "warehouse", "responsible_person"
    )
    serializer_class = StockAdjustmentSerializer

    def put(self, request, pk, **kwargs):
        return self.http_method_not_allowed(request)

    def patch(self, request, pk, **kwargs):
        return self.http_method_not_allowed(request)

    def delete(self, request, pk, **kwargs):
        return self.http_method_not_allowed(request)


def _transfer_side_location(transfer, side: str):
    """Return ``(branch_id, warehouse_id)`` for one side of a transfer.

    A transfer side is always exactly one of branch or warehouse, so callers pass
    the pair straight to :func:`assert_user_location_access`.
    """
    if side == "source":
        return transfer.source_branch_id, transfer.source_warehouse_id
    return transfer.target_branch_id, transfer.target_warehouse_id


def _get_transfer_for_action(view, request, pk, side: str):
    """Load a transfer and assert the actor may act on the relevant side.

    ``ModelCRUDView`` dispatches ``?action=`` before ever calling ``get_object()``,
    and ``get_object()`` reads the unscoped class-level ``queryset``, so neither
    path applied the view's ``branch_field`` scoping — any holder of
    ``stock_transfer:edit`` could approve, ship, receive or reject a transfer on
    any branch by UUID.

    The lookup deliberately stays unscoped and authorization is asserted on the
    side the action acts upon, because a transfer legitimately spans two
    locations: filtering by source would hide a warehouse-to-branch transfer from
    the very branch manager entitled to receive it.

    - ``source`` — approve / partial_approve / ship / reject are performed by
      whoever owns the stock being moved out.
    - ``target`` — receive is performed by whoever owns the destination.
    """
    transfer = view.queryset.filter(pk=pk).first()
    if transfer is None:
        return None
    branch_id, warehouse_id = _transfer_side_location(transfer, side)
    if branch_id is None and warehouse_id is None:
        raise DomainAPIException(
            error_code=ErrorCode.VALIDATION_ERROR,
            user_message=(
                f"Transfer {side} location is not set; cannot authorize this action."
            ),
            status_code=400,
        )
    assert_user_location_access(request.user, branch_id=branch_id, warehouse_id=warehouse_id)
    return transfer


def _transfer_action(view, request, pk, action_fn, message: str, side: str = "source"):
    transfer = _get_transfer_for_action(view, request, pk, side)
    if transfer is None:
        return error_response(
            message="Transfer not found.",
            error_code=str(ErrorCode.NOT_FOUND),
            http_status=status.HTTP_404_NOT_FOUND,
        )
    updated = action_fn(transfer, user=request.user)
    return success_response(
        data=StockTransferSerializer(updated).data,
        message=message,
    )


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "GET": {
            "summary": "List stock transfers",
            "description": (
                "Lists transfers with branch scoping. "
                "Workflow actions via ?action= on PATCH/POST."
            ),
        },
        "POST": {
            "summary": "Create transfer",
            "description": "Creates a stock transfer.",
        },
    },
)
class StockTransferListCreateView(BranchScopedInventoryView):
    feature_key = "stock_transfer"
    permission_classes = [HasFeaturePermission.require("stock_transfer", "view")]
    queryset = (
        StockTransfer.objects.prefetch_related("lines__product")
        .select_related(
            "source_branch",
            "source_warehouse",
            "target_branch",
            "target_warehouse",
            "requested_by",
        )
        .order_by("-created_at")
    )
    serializer_class = StockTransferSerializer
    branch_field = "source_branch_id"


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "GET": {"summary": "Retrieve transfer", "description": "Returns a transfer."},
        "PATCH": {
            "summary": "Update transfer or run action",
            "description": (
                "Partial update or workflow action: approve, reject, "
                "partial_approve, ship, receive."
            ),
        },
        "POST": {
            "summary": "Run transfer action",
            "description": "POST with ?action= for workflow transitions.",
        },
    },
)
class StockTransferDetailView(BranchScopedDetailView):
    feature_key = "stock_transfer"
    permission_classes = [HasFeaturePermission.require("stock_transfer", "view")]
    queryset = StockTransfer.objects.prefetch_related("lines").select_related(
        "source_branch",
        "source_warehouse",
        "target_branch",
        "target_warehouse",
        "requested_by",
    )
    serializer_class = StockTransferSerializer
    branch_field = "source_branch_id"

    def get_queryset(self):
        """A transfer spans two locations, so visibility is the union of them.

        Scoping on the source alone hides a warehouse-to-branch transfer from the
        branch that is supposed to receive it — `source_branch` is NULL for those
        — and hides an inbound delivery from a branch manager entirely. The source
        party approves and ships, the target party receives, so both need to see
        it; the per-action assertions in ``_transfer_action`` still decide who may
        perform which transition.
        """
        branch_ids, warehouse_ids = get_user_location_scope_ids(self.request.user)
        if branch_ids is None and warehouse_ids is None:
            return super().get_queryset()

        condition = Q()
        matched = False
        for field, ids in (
            ("source_branch_id", branch_ids),
            ("target_branch_id", branch_ids),
            ("source_warehouse_id", warehouse_ids),
            ("target_warehouse_id", warehouse_ids),
        ):
            if ids:
                condition |= Q(**{f"{field}__in": ids})
                matched = True
        if not matched:
            return self.queryset.none()
        return self.queryset.filter(condition)
    branch_field = "source_branch_id"
    actions = {
        "approve": lambda v, r, pk: _transfer_action(
            v, r, pk, TransferService.approve, "Transfer approved.", side="source"
        ),
        "reject": lambda v, r, pk: _transfer_action(
            v, r, pk, TransferService.reject, "Transfer rejected.", side="source"
        ),
        "ship": lambda v, r, pk: _transfer_action(
            v, r, pk, TransferService.ship, "Transfer shipped.", side="source"
        ),
        # Receiving is done by the destination, not the source.
        "receive": lambda v, r, pk: _transfer_action(
            v, r, pk, TransferService.receive, "Transfer received.", side="target"
        ),
        "partial_approve": lambda v, r, pk: _partial_approve_action(v, r, pk),
    }


def _partial_approve_action(view, request, pk):
    transfer = _get_transfer_for_action(view, request, pk, side="source")
    if transfer is None:
        return error_response(
            message="Transfer not found.",
            error_code=str(ErrorCode.NOT_FOUND),
            http_status=status.HTTP_404_NOT_FOUND,
        )
    line_quantities = request.data.get("line_quantities", {})
    updated = TransferService.partial_approve(
        transfer, line_quantities, user=request.user
    )
    return success_response(
        data=StockTransferSerializer(updated).data,
        message="Transfer partially approved.",
    )


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "GET": {
            "summary": "List stock requests",
            "description": "Lists replenishment requests with ?branch= filter.",
        },
        "POST": {
            "summary": "Create request",
            "description": "Creates a stock request.",
        },
    },
)
def _request_action(view, request, pk, action):
    """Authorize and run a stock-request action.

    The requesting branch raises the request, so it (or its manager) approves and
    rejects. Fulfilment moves stock *out* of the source, so it is restricted to
    whoever is scoped to that source - a warehouse manager for a warehouse
    request, or a branch manager/owner for a branch-to-branch one.
    """
    stock_request = view.get_queryset().filter(pk=pk).first()
    if stock_request is None:
        return error_response(
            message="Stock request not found.",
            error_code=str(ErrorCode.NOT_FOUND),
            http_status=status.HTTP_404_NOT_FOUND,
        )

    if action in ("approve", "reject"):
        # The raiser owns the decision; a warehouse fulfilling does not.
        assert_user_branch_access(request.user, stock_request.requesting_branch_id)
        if action == "reject":
            updated = TransferService.reject_request(stock_request, user=request.user)
            message = "Stock request rejected."
        else:
            updated = TransferService.approve_request(
                stock_request,
                user=request.user,
                line_quantities=request.data.get("line_quantities"),
            )
            message = "Stock request approved."
        return success_response(
            data=StockRequestSerializer(updated).data,
            message=message,
        )

    if stock_request.source_warehouse_id:
        assert_user_warehouse_access(
            request.user, stock_request.source_warehouse_id
        )
    elif stock_request.source_branch_id:
        assert_user_branch_access(request.user, stock_request.source_branch_id)
    else:
        raise DomainAPIException(
            error_code=ErrorCode.VALIDATION_ERROR,
            user_message="The request does not name a source to supply from.",
            status_code=400,
        )

    transfer = TransferService.fulfil_request(
        stock_request,
        user=request.user,
        line_quantities=request.data.get("line_quantities"),
    )
    stock_request.refresh_from_db()
    return success_response(
        data={
            "request": StockRequestSerializer(stock_request).data,
            "transfer": StockTransferSerializer(transfer).data,
        },
        message="Stock request fulfilled.",
    )


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "GET": {
            "summary": "List stock requests",
            "description": (
                "Lists replenishment requests with ?branch= filter. Use "
                "?incoming=true to list the requests addressed to a warehouse you "
                "manage, as the fulfilling side."
            ),
        },
        "POST": {
            "summary": "Create request",
            "description": "Creates a stock request.",
        },
    },
)
class StockRequestListCreateView(BranchScopedInventoryView):
    queryset = (
        StockRequest.objects.select_related(
            "requested_by", "approved_by", "fulfilled_by", "fulfilled_transfer"
        )
        .prefetch_related("lines")
        .order_by("-created_at")
    )
    serializer_class = StockRequestSerializer
    branch_field = "requesting_branch_id"

    def get_queryset(self):
        if self.request.query_params.get("incoming") in ("1", "true", "True"):
            # The fulfilling side is not the raising branch, so branch scoping
            # would hide exactly the requests it exists to fulfil. Scope by the
            # source warehouse instead.
            return apply_warehouse_scope(
                StockRequest.objects.select_related(
                    "requested_by", "approved_by", "fulfilled_by", "fulfilled_transfer"
                )
                .prefetch_related("lines")
                .order_by("-created_at"),
                self.request.user,
                warehouse_field="source_warehouse_id",
            )
        return super().get_queryset()


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "GET": {
            "summary": "Retrieve request",
            "description": "Returns a stock request.",
        },
        "PATCH": {
            "summary": "Update request or run action",
            "description": (
                "Workflow action via ?action= on PATCH/POST: approve, reject, fulfil."
            ),
        },
    },
)
class StockRequestDetailView(BranchScopedDetailView):
    queryset = StockRequest.objects.select_related(
        "requested_by", "approved_by", "fulfilled_by", "fulfilled_transfer"
    ).prefetch_related("lines")
    serializer_class = StockRequestSerializer
    branch_field = "requesting_branch_id"

    def get_queryset(self):
        """A request is actionable by the branch that raised it *or* by whoever
        is scoped to its source warehouse, so the two scopes are unioned.

        Branch scoping alone would hide a warehouse's inbound requests (the
        warehouse serves other branches, not necessarily the requesting one), and
        warehouse scoping alone would expose every branch's outbound requests to
        a warehouse manager. The per-action assertions in ``_request_action``
        still decide who may approve versus fulfil.
        """
        branch_ids, warehouse_ids = get_user_location_scope_ids(self.request.user)
        if branch_ids is None and warehouse_ids is None:
            return super().get_queryset()

        condition = Q()
        matched = False
        if branch_ids:
            condition |= Q(requesting_branch_id__in=branch_ids)
            matched = True
        if warehouse_ids:
            condition |= Q(source_warehouse_id__in=warehouse_ids)
            matched = True
        if not matched:
            return self.queryset.none()
        return self.queryset.filter(condition)

    actions = {
        "approve": lambda v, r, pk: _request_action(v, r, pk, "approve"),
        "reject": lambda v, r, pk: _request_action(v, r, pk, "reject"),
        "fulfil": lambda v, r, pk: _request_action(v, r, pk, "fulfil"),
    }


@document_inventory_get_api_view(
    tags=[INVENTORY_TENANT_TAG],
    summary="List stock movements",
    description="Read-only audit log of stock mutations with ?branch= filter.",
    response_serializer=StockMovementSerializer,
    many=True,
)
class StockMovementListView(APIView):
    permission_classes = [HasFeaturePermission.require("inventory", "view")]

    def get(self, request):
        qs = StockMovement.objects.select_related(
            "stock_level", "stock_level__branch", "performed_by"
        ).order_by("-created_at")
        stock_levels = scope_queryset_by_branch_access(
            StockLevel.objects.all(),
            request.user,
            branch_field="branch_id",
            branch_filter_id=request.query_params.get("branch"),
        )
        qs = qs.filter(stock_level__in=stock_levels)
        serializer = StockMovementSerializer(qs[:500], many=True)
        return success_response(
            data=serializer.data,
            message="Stock movements retrieved.",
        )


@document_inventory_get_api_view(
    tags=[INVENTORY_TENANT_TAG],
    summary="Get replenishment options",
    description=(
        "Returns ranked internal stock sources for a product at a branch. "
        "Query params: product, branch."
    ),
    response_serializer=ReplenishmentOptionSerializer,
    many=True,
)
class ReplenishmentOptionsView(APIView):
    permission_classes = [HasFeaturePermission.require("inventory", "view")]

    def get(self, request):
        product_id = request.query_params.get("product")
        branch_id = request.query_params.get("branch")
        if not product_id or not branch_id:
            return error_response(
                message="product and branch query params are required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            assert_user_branch_access(request.user, branch_id)
        except DomainAPIException as exc:
            return error_response(
                message=exc.user_message,
                error_code=exc.error_code,
                http_status=exc.status_code,
            )
        from uuid import UUID

        try:
            include_other = get_user_branch_scope_ids(request.user) is None
            options = DashboardService.replenishment_options(
                product_id=UUID(product_id),
                branch_id=UUID(branch_id),
                user=request.user,
                include_other_branches=include_other,
            )
        except (TypeError, ValueError):
            return error_response(
                message="Invalid product or branch UUID.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=options, message="Replenishment options retrieved."
        )
