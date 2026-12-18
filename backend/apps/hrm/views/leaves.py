from decimal import Decimal
from django.db import transaction
from rest_framework import status
from rest_framework.permissions import SAFE_METHODS
from apps.access.permissions import HasFeaturePermission
from shared.pagination import CursorPagination
from shared.responses import success_response, error_response
from apps.hrm.models import Employee, Leave, LeaveBalance
from apps.hrm.serializers import LeaveSerializer, LeaveBalanceSerializer
from apps.hrm.views.base import BranchScopedHrmView


class LeaveListCreateView(BranchScopedHrmView):
    queryset = Leave.objects.select_related(
        "employee", "leave_type", "approved_by"
    ).order_by("-from_date")
    serializer_class = LeaveSerializer
    permission_classes = [HasFeaturePermission.require("leaves", "view")]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("leaves", "view")()]
        return [HasFeaturePermission.require("leaves", "edit")()]

    def get_queryset(self):
        qs = super().get_queryset()
        employee = self.request.query_params.get("employee")
        if employee:
            qs = qs.filter(employee_id=employee)
        leave_status = self.request.query_params.get("status")
        if leave_status:
            qs = qs.filter(status=leave_status)
        return qs

    def get_success_message(self, action: str) -> str:
        return {
            "list": "Leaves retrieved successfully.",
            "create": "Leave request submitted successfully.",
        }.get(action, "Operation successful.")


def _calculate_leave_days(leave: Leave) -> Decimal:
    raw_days = Decimal((leave.to_date - leave.from_date).days + 1)
    if raw_days <= 0:
        return Decimal("0")
    if leave.from_date == leave.to_date:
        if leave.from_type == Leave.DAY_TYPE_HALF or leave.to_type == Leave.DAY_TYPE_HALF:
            return Decimal("0.5")
        return Decimal("1.0")
    total = raw_days
    if leave.from_type == Leave.DAY_TYPE_HALF:
        total -= Decimal("0.5")
    if leave.to_type == Leave.DAY_TYPE_HALF:
        total -= Decimal("0.5")
    return max(total, Decimal("0.5"))


def _approve_leave(view, request, pk):
    from shared.tenancy.helpers import is_tenant_admin_user

    target = view.get_object()
    approver = Employee.objects.filter(user=request.user).first()
    with transaction.atomic():
        leave = (
            Leave.objects.select_for_update()
            .select_related("employee", "leave_type")
            .get(pk=target.pk)
        )
        if leave.status != Leave.STATUS_APPLIED:
            return error_response(
                message="Only applied leaves can be approved.",
                error_code="INVALID_STATUS",
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        if (
            leave.employee.user_id
            and leave.employee.user_id == request.user.id
            and not is_tenant_admin_user(request.user)
        ):
            return error_response(
                message="You cannot approve your own leave request.",
                error_code="PERMISSION_DENIED",
                http_status=status.HTTP_403_FORBIDDEN,
            )
        days = _calculate_leave_days(leave)
        balance, _ = LeaveBalance.objects.select_for_update().get_or_create(
            employee=leave.employee,
            leave_type=leave.leave_type,
            year=leave.from_date.year,
            defaults={
                "allocated_days": leave.leave_type.max_days_per_year or 0,
                "used_days": 0,
            },
        )
        allocated = balance.allocated_days or Decimal("0")
        used = balance.used_days or Decimal("0")
        if allocated > 0 and used + days > allocated:
            return error_response(
                message="Insufficient leave balance remaining.",
                error_code="INSUFFICIENT_BALANCE",
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        leave.status = Leave.STATUS_APPROVED
        leave.approved_by = approver
        leave.save(update_fields=["status", "approved_by", "updated_at"])
        balance.used_days = used + days
        balance.save(update_fields=["used_days", "updated_at"])
    return success_response(
        data=LeaveSerializer(leave).data,
        message="Leave approved successfully.",
    )


def _reject_leave(view, request, pk):
    target = view.get_object()
    with transaction.atomic():
        leave = Leave.objects.select_for_update().get(pk=target.pk)
        if leave.status != Leave.STATUS_APPLIED:
            return error_response(
                message="Only applied leaves can be rejected.",
                error_code="INVALID_STATUS",
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        reason = request.data.get("rejection_reason", "")
        leave.status = Leave.STATUS_REJECTED
        leave.rejection_reason = reason
        leave.save(update_fields=["status", "rejection_reason", "updated_at"])
    return success_response(
        data=LeaveSerializer(leave).data,
        message="Leave rejected.",
    )


def _cancel_leave(view, request, pk):
    target = view.get_object()
    with transaction.atomic():
        leave = (
            Leave.objects.select_for_update()
            .select_related("employee", "leave_type")
            .get(pk=target.pk)
        )
        if leave.status not in (Leave.STATUS_APPLIED, Leave.STATUS_APPROVED):
            return error_response(
                message="This leave cannot be cancelled.",
                error_code="INVALID_STATUS",
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        was_approved = leave.status == Leave.STATUS_APPROVED
        days = _calculate_leave_days(leave) if was_approved else Decimal("0")
        leave.status = Leave.STATUS_CANCELLED
        leave.save(update_fields=["status", "updated_at"])
        if was_approved:
            balance = (
                LeaveBalance.objects.select_for_update()
                .filter(
                    employee=leave.employee,
                    leave_type=leave.leave_type,
                    year=leave.from_date.year,
                )
                .first()
            )
            if balance is not None:
                balance.used_days = max(
                    Decimal("0"), (balance.used_days or Decimal("0")) - days
                )
                balance.save(update_fields=["used_days", "updated_at"])
    return success_response(
        data=LeaveSerializer(leave).data,
        message="Leave cancelled.",
    )


class LeaveDetailView(BranchScopedHrmView):
    queryset = Leave.objects.select_related("employee__branch", "leave_type", "approved_by")
    serializer_class = LeaveSerializer
    permission_classes = [HasFeaturePermission.require("leaves", "view")]
    pagination_class = CursorPagination

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("leaves", "view")()]
        return [HasFeaturePermission.require("leaves", "edit")()]
    actions = {
        "approve": _approve_leave,
        "reject": _reject_leave,
        "cancel": _cancel_leave,
    }

    def get_success_message(self, action: str) -> str:
        return {
            "retrieve": "Leave retrieved successfully.",
            "update": "Leave updated successfully.",
            "delete": "Leave deleted successfully.",
        }.get(action, "Operation successful.")


class LeaveBalanceListView(BranchScopedHrmView):
    queryset = LeaveBalance.objects.select_related(
        "employee__branch", "leave_type"
    ).order_by(
        "-year"
    )
    serializer_class = LeaveBalanceSerializer
    permission_classes = [HasFeaturePermission.require("leaves", "view")]
    pagination_class = CursorPagination

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [HasFeaturePermission.require("leaves", "view")()]
        return [HasFeaturePermission.require("leaves", "edit")()]

    def get_queryset(self):
        qs = super().get_queryset()
        employee = self.request.query_params.get("employee")
        if employee:
            qs = qs.filter(employee_id=employee)
        year = self.request.query_params.get("year")
        if year:
            qs = qs.filter(year=year)
        return qs

    def get_success_message(self, action: str) -> str:
        return {
            "list": "Leave balances retrieved successfully.",
            "create": "Leave balance created successfully.",
        }.get(action, "Operation successful.")
