"""Warehouse and supplier views."""

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.views import APIView

from apps.access.permissions import HasFeaturePermission
from apps.inventory.models import Supplier, Warehouse
from apps.inventory.openapi import INVENTORY_TENANT_TAG, document_crud_view
from apps.inventory.serializers.locations import SupplierSerializer, WarehouseSerializer
from apps.inventory.services.manager import assign_warehouse_manager
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.tenancy.helpers import assert_user_warehouse_access
from shared.views import ModelCRUDView


class InventoryListCreateView(ModelCRUDView):
    permission_classes = [HasFeaturePermission.require("inventory", "view")]
    pagination_class = None

    def get_permissions(self):
        if self.request.method == "POST":
            return [HasFeaturePermission.require("inventory", "edit")()]
        return super().get_permissions()


class InventoryDetailView(InventoryListCreateView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [HasFeaturePermission.require("inventory", "view")()]
        return [HasFeaturePermission.require("inventory", "edit")()]


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "GET": {
            "summary": "List warehouses",
            "description": (
                "Lists tenant warehouses ordered by name. "
                "Requires inventory view permission."
            ),
        },
        "POST": {
            "summary": "Create warehouse",
            "description": "Creates a warehouse. Requires inventory edit permission.",
        },
    },
)
class WarehouseListCreateView(InventoryListCreateView):
    queryset = Warehouse.objects.select_related("manager").order_by("name")
    serializer_class = WarehouseSerializer


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "GET": {"summary": "Retrieve warehouse", "description": "Returns a warehouse."},
        "PUT": {"summary": "Replace warehouse", "description": "Replaces a warehouse."},
        "PATCH": {"summary": "Update warehouse", "description": "Updates a warehouse."},
        "DELETE": {
            "summary": "Delete warehouse",
            "description": "Deletes a warehouse.",
        },
    },
)
class WarehouseDetailView(InventoryDetailView):
    queryset = Warehouse.objects.select_related("manager").all()
    serializer_class = WarehouseSerializer


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "GET": {
            "summary": "List suppliers",
            "description": (
                "Lists tenant suppliers ordered by name. "
                "Requires inventory view permission."
            ),
        },
        "POST": {
            "summary": "Create supplier",
            "description": "Creates a supplier. Requires inventory edit permission.",
        },
    },
)
class SupplierListCreateView(InventoryListCreateView):
    queryset = Supplier.objects.order_by("name")
    serializer_class = SupplierSerializer


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "GET": {"summary": "Retrieve supplier", "description": "Returns a supplier."},
        "PUT": {"summary": "Replace supplier", "description": "Replaces a supplier."},
        "PATCH": {"summary": "Update supplier", "description": "Updates a supplier."},
        "DELETE": {"summary": "Delete supplier", "description": "Deletes a supplier."},
    },
)
class SupplierDetailView(InventoryDetailView):
    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer


@extend_schema(
    tags=[INVENTORY_TENANT_TAG],
    summary="Assign warehouse manager",
    description=(
        "Assigns a tenant user as the manager for a warehouse. Syncs the warehouse "
        "manager FK and warehouse_manager UserRole scoped to this warehouse. Requires "
        "warehouses edit permission."
    ),
    request={
        "application/json": {
            "type": "object",
            "properties": {"user_id": {"type": "string", "format": "uuid"}},
            "required": ["user_id"],
        }
    },
    responses={
        status.HTTP_200_OK: OpenApiResponse(description="Updated warehouse envelope."),
        status.HTTP_404_NOT_FOUND: OpenApiResponse(
            description="Warehouse or user not found."
        ),
    },
)
class WarehouseManagerAssignView(APIView):
    permission_classes = [HasFeaturePermission.require("warehouses", "edit")]

    def post(self, request, pk):
        warehouse = Warehouse.objects.filter(pk=pk).first()
        if warehouse is None:
            return error_response(
                message="Warehouse not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        # The target warehouse must be one the actor is scoped to, otherwise any
        # holder of warehouses:edit could hand a warehouse to a user outside their
        # branch and mint themselves tenant-wide stock visibility.
        assert_user_warehouse_access(request.user, warehouse.id)
        from django.contrib.auth import get_user_model

        user_id = request.data.get("user_id")
        user = get_user_model().objects.filter(pk=user_id).first()
        if user is None:
            return error_response(
                message="User not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        assign_warehouse_manager(warehouse, user)
        return success_response(
            data=WarehouseSerializer(warehouse).data,
            message="Warehouse manager assigned.",
        )
