from rest_framework.permissions import SAFE_METHODS
from apps.access.permissions import HasFeaturePermission
from shared.views import ModelCRUDView
from apps.hrm.models import Department
from apps.hrm.serializers import DepartmentSerializer


class DepartmentListCreateView(ModelCRUDView):
    queryset = Department.objects.select_related("hod").order_by("name")
    serializer_class = DepartmentSerializer
    permission_classes = [HasFeaturePermission.require("departments", "view")]
    pagination_class = None

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("departments", "view")()]
        return [HasFeaturePermission.require("departments", "edit")()]

    def get_success_message(self, action: str) -> str:
        return {
            "list": "Departments retrieved successfully.",
            "create": "Department created successfully.",
        }.get(action, "Operation successful.")


class DepartmentDetailView(ModelCRUDView):
    queryset = Department.objects.select_related("hod")
    serializer_class = DepartmentSerializer
    permission_classes = [HasFeaturePermission.require("departments", "view")]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("departments", "view")()]
        return [HasFeaturePermission.require("departments", "edit")()]

    def get_success_message(self, action: str) -> str:
        return {
            "retrieve": "Department retrieved successfully.",
            "update": "Department updated successfully.",
            "delete": "Department deleted successfully.",
        }.get(action, "Operation successful.")
