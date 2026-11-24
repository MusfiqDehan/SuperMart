from rest_framework import serializers
from apps.hrm.models import Department


class DepartmentSerializer(serializers.ModelSerializer):
    hod_name = serializers.CharField(
        source="hod.full_name", read_only=True, default=None
    )
    employee_count = serializers.SerializerMethodField()

    class Meta:
        model = Department
        fields = [
            "id",
            "name",
            "description",
            "hod",
            "hod_name",
            "employee_count",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_employee_count(self, obj):
        return obj.employees.filter(is_deleted=False).count()
