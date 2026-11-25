from rest_framework.permissions import SAFE_METHODS
from apps.access.permissions import HasFeaturePermission
from shared.views import ModelCRUDView
from apps.hrm.models import Shift
from apps.hrm.serializers import ShiftSerializer


class ShiftListCreateView(ModelCRUDView):
    queryset = Shift.objects.all().order_by("name")
    serializer_class = ShiftSerializer
    permission_classes = [HasFeaturePermission.require("shifts", "view")]
    pagination_class = None

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("shifts", "view")()]
        return [HasFeaturePermission.require("shifts", "edit")()]

    def get_success_message(self, action: str) -> str:
        return {
            "list": "Shifts retrieved successfully.",
            "create": "Shift created successfully.",
        }.get(action, "Operation successful.")


class ShiftDetailView(ModelCRUDView):
    queryset = Shift.objects.all()
    serializer_class = ShiftSerializer
    permission_classes = [HasFeaturePermission.require("shifts", "view")]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("shifts", "view")()]
        return [HasFeaturePermission.require("shifts", "edit")()]

    def get_success_message(self, action: str) -> str:
        return {
            "retrieve": "Shift retrieved successfully.",
            "update": "Shift updated successfully.",
            "delete": "Shift deleted successfully.",
        }.get(action, "Operation successful.")
