from rest_framework import serializers
from apps.hrm.models import Attendance
from shared.tenancy.helpers import assert_user_branch_access


class AttendanceSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)

    class Meta:
        model = Attendance
        fields = [
            "id",
            "employee",
            "employee_name",
            "date",
            "clock_in",
            "clock_out",
            "status",
            "remarks",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, data):
        request = (self.context or {}).get("request")
        instance = getattr(self, "instance", None)
        employee = data.get("employee", instance.employee if instance is not None else None)
        if request is not None and employee is not None:
            assert_user_branch_access(request.user, employee.branch_id)
        return data
