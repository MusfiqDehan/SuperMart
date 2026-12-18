from rest_framework import serializers
from apps.hrm.models import Leave, LeaveBalance
from shared.tenancy.helpers import assert_user_branch_access


class LeaveSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    leave_type_name = serializers.CharField(source="leave_type.name", read_only=True)
    approved_by_name = serializers.CharField(
        source="approved_by.full_name", read_only=True, default=None
    )

    class Meta:
        model = Leave
        fields = [
            "id",
            "employee",
            "employee_name",
            "leave_type",
            "leave_type_name",
            "from_date",
            "to_date",
            "from_type",
            "to_type",
            "reason",
            "status",
            "rejection_reason",
            "approved_by",
            "approved_by_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "rejection_reason",
            "approved_by",
            "created_at",
            "updated_at",
        ]

    def validate(self, data):
        request = (self.context or {}).get("request")
        instance = getattr(self, "instance", None)
        if instance is not None and instance.status != Leave.STATUS_APPLIED:
            raise serializers.ValidationError(
                "Leaves cannot be modified after they are approved, rejected, or cancelled."
            )
        employee = data.get("employee", instance.employee if instance is not None else None)
        if request is not None and employee is not None:
            assert_user_branch_access(request.user, employee.branch_id)
        from_date = data.get("from_date", instance.from_date if instance else None)
        to_date = data.get("to_date", instance.to_date if instance else None)
        if from_date and to_date and from_date > to_date:
            raise serializers.ValidationError(
                {"to_date": "End date must be after start date."}
            )
        return data


class LeaveBalanceSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    leave_type_name = serializers.CharField(source="leave_type.name", read_only=True)
    remaining_days = serializers.ReadOnlyField()

    class Meta:
        model = LeaveBalance
        fields = [
            "id",
            "employee",
            "employee_name",
            "leave_type",
            "leave_type_name",
            "year",
            "allocated_days",
            "used_days",
            "remaining_days",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "used_days", "created_at", "updated_at"]

    def validate(self, data):
        request = (self.context or {}).get("request")
        instance = getattr(self, "instance", None)
        employee = data.get("employee", instance.employee if instance is not None else None)
        if request is not None and employee is not None:
            assert_user_branch_access(request.user, employee.branch_id)
        return data
