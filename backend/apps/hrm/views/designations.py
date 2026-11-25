from rest_framework.permissions import SAFE_METHODS
from apps.access.permissions import HasFeaturePermission
from shared.views import ModelCRUDView
from apps.hrm.models import Designation
from apps.hrm.serializers import DesignationSerializer


class DesignationListCreateView(ModelCRUDView):
    queryset = Designation.objects.all().order_by("name")
    serializer_class = DesignationSerializer
    permission_classes = [HasFeaturePermission.require("designations", "view")]
    pagination_class = None

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("designations", "view")()]
        return [HasFeaturePermission.require("designations", "edit")()]

    def get_success_message(self, action: str) -> str:
        return {
            "list": "Designations retrieved successfully.",
            "create": "Designation created successfully.",
        }.get(action, "Operation successful.")


class DesignationDetailView(ModelCRUDView):
    queryset = Designation.objects.all()
    serializer_class = DesignationSerializer
    permission_classes = [HasFeaturePermission.require("designations", "view")]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("designations", "view")()]
        return [HasFeaturePermission.require("designations", "edit")()]

    def get_success_message(self, action: str) -> str:
        return {
            "retrieve": "Designation retrieved successfully.",
            "update": "Designation updated successfully.",
            "delete": "Designation deleted successfully.",
        }.get(action, "Operation successful.")
