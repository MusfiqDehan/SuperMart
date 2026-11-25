from rest_framework.permissions import SAFE_METHODS
from apps.access.permissions import HasFeaturePermission
from shared.pagination import CursorPagination
from apps.hrm.models import Attendance
from apps.hrm.serializers import AttendanceSerializer
from apps.hrm.views.base import BranchScopedHrmView


class AttendanceListCreateView(BranchScopedHrmView):
    queryset = Attendance.objects.select_related("employee__branch").order_by("-date")
    serializer_class = AttendanceSerializer
    permission_classes = [HasFeaturePermission.require("attendance", "view")]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("attendance", "view")()]
        return [HasFeaturePermission.require("attendance", "edit")()]

    def get_queryset(self):
        qs = super().get_queryset()
        employee = self.request.query_params.get("employee")
        if employee:
            qs = qs.filter(employee_id=employee)
        date = self.request.query_params.get("date")
        if date:
            qs = qs.filter(date=date)
        att_status = self.request.query_params.get("status")
        if att_status:
            qs = qs.filter(status=att_status)
        return qs

    def get_success_message(self, action: str) -> str:
        return {
            "list": "Attendance records retrieved successfully.",
            "create": "Attendance record created successfully.",
        }.get(action, "Operation successful.")


class AttendanceDetailView(BranchScopedHrmView):
    queryset = Attendance.objects.select_related("employee__branch")
    serializer_class = AttendanceSerializer
    permission_classes = [HasFeaturePermission.require("attendance", "view")]
    pagination_class = CursorPagination

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("attendance", "view")()]
        return [HasFeaturePermission.require("attendance", "edit")()]

    def get_success_message(self, action: str) -> str:
        return {
            "retrieve": "Attendance record retrieved successfully.",
            "update": "Attendance record updated successfully.",
            "delete": "Attendance record deleted successfully.",
        }.get(action, "Operation successful.")
