from rest_framework import serializers
from apps.hrm.models import EmployeeSalary, Payslip


class EmployeeSalarySerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(
        source="employee.employee_code", read_only=True
    )

    class Meta:
        model = EmployeeSalary
        fields = [
            "id",
            "employee",
            "employee_name",
            "employee_code",
            "month",
            "year",
            "basic_salary",
            "allowances",
            "deductions",
            "gross_salary",
            "net_salary",
            "payment_date",
            "status",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, data):
        instance = getattr(self, "instance", None)
        basic = data.get(
            "basic_salary",
            instance.basic_salary if instance is not None else 0,
        )
        allowances = data.get(
            "allowances",
            instance.allowances if instance is not None else 0,
        )
        deductions = data.get(
            "deductions",
            instance.deductions if instance is not None else 0,
        )
        data["gross_salary"] = basic + allowances
        data["net_salary"] = data["gross_salary"] - deductions
        return data


class PayslipSerializer(serializers.ModelSerializer):
    salary_detail = EmployeeSalarySerializer(source="salary", read_only=True)

    class Meta:
        model = Payslip
        fields = [
            "id",
            "salary",
            "salary_detail",
            "generated_at",
        ]
        read_only_fields = ["id", "generated_at"]
