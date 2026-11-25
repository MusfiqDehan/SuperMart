from rest_framework.permissions import SAFE_METHODS
from apps.access.permissions import HasFeaturePermission
from shared.views import ModelCRUDView
from apps.hrm.models import LeaveType
from apps.hrm.serializers import LeaveTypeSerializer


class LeaveTypeListCreateView(ModelCRUDView):
    queryset = LeaveType.objects.all().order_by("name")
    serializer_class = LeaveTypeSerializer
    permission_classes = [HasFeaturePermission.require("leaves", "view")]
    pagination_class = None

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("leaves", "view")()]
        return [HasFeaturePermission.require("leaves", "edit")()]

    def get_success_message(self, action: str) -> str:
        return {
            "list": "Leave types retrieved successfully.",
            "create": "Leave type created successfully.",
        }.get(action, "Operation successful.")


class LeaveTypeDetailView(ModelCRUDView):
    queryset = LeaveType.objects.all()
    serializer_class = LeaveTypeSerializer
    permission_classes = [HasFeaturePermission.require("leaves", "view")]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("leaves", "view")()]
        return [HasFeaturePermission.require("leaves", "edit")()]

    def get_success_message(self, action: str) -> str:
        return {
            "retrieve": "Leave type retrieved successfully.",
            "update": "Leave type updated successfully.",
            "delete": "Leave type deleted successfully.",
        }.get(action, "Operation successful.")
