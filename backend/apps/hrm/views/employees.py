from rest_framework.permissions import SAFE_METHODS
from apps.access.permissions import HasFeaturePermission
from shared.pagination import CursorPagination
from apps.hrm.models import Employee
from apps.hrm.serializers import EmployeeListSerializer, EmployeeDetailSerializer
from apps.hrm.views.base import BranchScopedHrmView


class EmployeeListCreateView(BranchScopedHrmView):
    # These query `Employee` itself, so the branch is a direct column rather
    # than reached through an `employee` relation.
    branch_field = "branch_id"
    queryset = Employee.objects.select_related(
        "department", "designation", "shift", "manager", "branch"
    ).order_by("full_name")
    serializer_class = EmployeeDetailSerializer
    permission_classes = [HasFeaturePermission.require("employees", "view")]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("employees", "view")()]
        return [HasFeaturePermission.require("employees", "edit")()]

    def get_serializer_class(self):
        if self.request.method == "GET":
            return EmployeeListSerializer
        return EmployeeDetailSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        status = self.request.query_params.get("status")
        if status:
            qs = qs.filter(status=status)
        department = self.request.query_params.get("department")
        if department:
            qs = qs.filter(department_id=department)
        designation = self.request.query_params.get("designation")
        if designation:
            qs = qs.filter(designation_id=designation)
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(full_name__icontains=search) | qs.filter(
                employee_code__icontains=search
            )
        return qs

    def get_success_message(self, action: str) -> str:
        return {
            "list": "Employees retrieved successfully.",
            "create": "Employee created successfully.",
        }.get(action, "Operation successful.")


class EmployeeDetailView(BranchScopedHrmView):
    branch_field = "branch_id"
    queryset = Employee.objects.select_related(
        "department", "designation", "shift", "manager", "branch"
    )
    serializer_class = EmployeeDetailSerializer
    permission_classes = [HasFeaturePermission.require("employees", "view")]
    pagination_class = CursorPagination

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("employees", "view")()]
        return [HasFeaturePermission.require("employees", "edit")()]

    def get_success_message(self, action: str) -> str:
        return {
            "retrieve": "Employee retrieved successfully.",
            "update": "Employee updated successfully.",
            "delete": "Employee deleted successfully.",
        }.get(action, "Operation successful.")
