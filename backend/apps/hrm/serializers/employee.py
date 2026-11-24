from rest_framework import serializers
from apps.hrm.models import Employee
from shared.tenancy.helpers import assert_user_branch_access, get_user_branch_scope_ids


class EmployeeListSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(
        source="department.name", read_only=True, default=None
    )
    designation_name = serializers.CharField(
        source="designation.name", read_only=True, default=None
    )
    shift_name = serializers.CharField(
        source="shift.name", read_only=True, default=None
    )
    manager_name = serializers.CharField(
        source="manager.full_name", read_only=True, default=None
    )
    branch_name = serializers.CharField(
        source="branch.name", read_only=True, default=None
    )

    class Meta:
        model = Employee
        fields = [
            "id",
            "employee_code",
            "full_name",
            "email",
            "phone",
            "gender",
            "department",
            "department_name",
            "designation",
            "designation_name",
            "shift",
            "shift_name",
            "manager",
            "manager_name",
            "branch",
            "branch_name",
            "joining_date",
            "status",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class EmployeeDetailSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(
        source="department.name", read_only=True, default=None
    )
    designation_name = serializers.CharField(
        source="designation.name", read_only=True, default=None
    )
    shift_name = serializers.CharField(
        source="shift.name", read_only=True, default=None
    )
    manager_name = serializers.CharField(
        source="manager.full_name", read_only=True, default=None
    )
    branch_name = serializers.CharField(
        source="branch.name", read_only=True, default=None
    )

    class Meta:
        model = Employee
        fields = [
            "id",
            "user",
            "employee_code",
            "full_name",
            "email",
            "phone",
            "date_of_birth",
            "gender",
            "blood_group",
            "nationality",
            "address",
            "city",
            "state",
            "country",
            "department",
            "department_name",
            "designation",
            "designation_name",
            "shift",
            "shift_name",
            "manager",
            "manager_name",
            "branch",
            "branch_name",
            "joining_date",
            "resignation_date",
            "status",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "user", "created_at", "updated_at"]

    def _actor(self):
        request = self.context.get("request")
        return getattr(request, "user", None)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        user = self._actor()
        if user is None or not getattr(user, "is_authenticated", False):
            return attrs
        branch = attrs.get("branch", getattr(self.instance, "branch", None))
        if branch is None:
            # Default a new employee to the caller's own branch when they have
            # exactly one, so the record is never created unscoped and then
            # invisible to the branch that owns it.
            scope = get_user_branch_scope_ids(user)
            if scope and len(scope) == 1:
                from apps.branch.models import Branch

                attrs["branch"] = Branch.objects.filter(pk=scope[0]).first()
        elif branch is not None:
            # get_queryset() only scopes reads, so a branch-scoped manager could
            # otherwise create staff in another branch.
            assert_user_branch_access(user, branch)
        return attrs

    def validate_employee_code(self, value):
        qs = Employee.objects.filter(employee_code=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Employee code already exists.")
        return value
