from rest_framework.permissions import SAFE_METHODS
from apps.access.permissions import HasFeaturePermission
from shared.pagination import CursorPagination
from apps.hrm.models import EmployeeSalary, Payslip
from apps.hrm.serializers import EmployeeSalarySerializer, PayslipSerializer
from apps.hrm.views.base import BranchScopedHrmView


class SalaryListCreateView(BranchScopedHrmView):
    queryset = EmployeeSalary.objects.select_related("employee__branch").order_by(
        "-year", "-month"
    )
    serializer_class = EmployeeSalarySerializer
    permission_classes = [HasFeaturePermission.require("payroll", "view")]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("payroll", "view")()]
        return [HasFeaturePermission.require("payroll", "edit")()]

    def get_queryset(self):
        qs = super().get_queryset()
        employee = self.request.query_params.get("employee")
        if employee:
            qs = qs.filter(employee_id=employee)
        month = self.request.query_params.get("month")
        if month:
            qs = qs.filter(month=month)
        year = self.request.query_params.get("year")
        if year:
            qs = qs.filter(year=year)
        sal_status = self.request.query_params.get("status")
        if sal_status:
            qs = qs.filter(status=sal_status)
        return qs

    def get_success_message(self, action: str) -> str:
        return {
            "list": "Salary records retrieved successfully.",
            "create": "Salary record created successfully.",
        }.get(action, "Operation successful.")


class SalaryDetailView(BranchScopedHrmView):
    queryset = EmployeeSalary.objects.select_related("employee__branch")
    serializer_class = EmployeeSalarySerializer
    permission_classes = [HasFeaturePermission.require("payroll", "view")]
    pagination_class = CursorPagination

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("payroll", "view")()]
        return [HasFeaturePermission.require("payroll", "edit")()]

    def get_success_message(self, action: str) -> str:
        return {
            "retrieve": "Salary record retrieved successfully.",
            "update": "Salary record updated successfully.",
            "delete": "Salary record deleted successfully.",
        }.get(action, "Operation successful.")


class PayslipListView(BranchScopedHrmView):
    # A payslip reaches its branch through the salary's employee.
    branch_field = "salary__employee__branch_id"
    queryset = Payslip.objects.select_related("salary__employee__branch").order_by(
        "-generated_at"
    )
    serializer_class = PayslipSerializer
    permission_classes = [HasFeaturePermission.require("payroll", "view")]
    pagination_class = CursorPagination

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("payroll", "view")()]
        return [HasFeaturePermission.require("payroll", "edit")()]

    def get_queryset(self):
        qs = super().get_queryset()
        employee = self.request.query_params.get("employee")
        if employee:
            qs = qs.filter(salary__employee_id=employee)
        return qs

    def get_success_message(self, action: str) -> str:
        return {
            "list": "Payslips retrieved successfully.",
            "create": "Payslip generated successfully.",
        }.get(action, "Operation successful.")
