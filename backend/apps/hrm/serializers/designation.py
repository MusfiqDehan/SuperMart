from rest_framework import serializers
from apps.hrm.models import Designation


class DesignationSerializer(serializers.ModelSerializer):
    employee_count = serializers.SerializerMethodField()

    class Meta:
        model = Designation
        fields = [
            "id",
            "name",
            "is_active",
            "employee_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_employee_count(self, obj):
        return obj.employees.filter(is_deleted=False).count()
