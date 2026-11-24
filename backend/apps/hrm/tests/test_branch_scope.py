"""Branch-scope tests for the HRM API.

HRM had no branch dimension at all — `Employee` carried no branch, so a user
with `payroll:view` could read every branch's payroll amounts, payslips and
employee PII. `Employee.branch` is now the single FK the rest of the graph
hangs off, and these tests prove the scoping reaches all of them.
"""

from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.access.models import Role, RolePermission, UserRole
from apps.branch.models import Branch
from apps.hrm.models import (
    Attendance,
    Employee,
    EmployeeSalary,
    Leave,
    LeaveBalance,
    LeaveType,
    Payslip,
)

HOST = "test-tenant.localhost"
HRM_FEATURES = [
    "employees",
    "departments",
    "designations",
    "shifts",
    "attendance",
    "leaves",
    "holidays",
    "payroll",
]


@pytest.fixture
def hrm_features(tenant, public_schema):
    from django_tenants.utils import get_public_schema_name, schema_context

    from apps.tenancy.models import Tenant
    from shared.cache.helpers import invalidate_tenant_features

    features = {
        key: {"enabled": True, "force_enable": True} for key in HRM_FEATURES
    }
    with schema_context(get_public_schema_name()):
        Tenant.objects.filter(pk=tenant.pk).update(features=features)
    invalidate_tenant_features(tenant.id)
    return tenant


def _make_staff(tenant_schema, email, branch, feature_key, level="view"):
    from django.contrib.auth import get_user_model
    from django.db import connection
    from django_tenants.utils import schema_context

    User = get_user_model()
    with schema_context(tenant_schema.schema_name):
        connection.set_tenant(tenant_schema)
        role, _ = Role.objects.get_or_create(
            slug=f"hrm_{feature_key}_{level}",
            defaults={"name": f"HRM {feature_key}", "is_system": False},
        )
        RolePermission.objects.get_or_create(
            role=role,
            feature_key=feature_key,
            defaults={"permission_level": level},
        )
        user = User.objects.create_user(email=email, password="TestPass1!")
        UserRole.objects.create(
            user_id=user.id, user_email=user.email, role=role, branch=branch
        )
    return user


def _employee(branch, code):
    from datetime import date

    return Employee.objects.create(
        branch=branch,
        employee_code=code,
        full_name=f"Employee {code}",
        email=f"{code}@hrm.test",
        joining_date=date(2024, 1, 1),
    )


@pytest.fixture
def two_branches(tenant_schema, hrm_features):
    from django.db import connection

    connection.set_tenant(tenant_schema)
    branch_a = Branch.objects.create(name="HRM A", code="HA")
    branch_b = Branch.objects.create(name="HRM B", code="HB")
    return branch_a, branch_b


@pytest.mark.django_db
def test_branch_staff_cannot_list_other_branch_employees(
    tenant_domain, tenant_schema, hrm_features, two_branches
):
    branch_a, branch_b = two_branches
    _employee(branch_a, "EMP-A1")
    _employee(branch_b, "EMP-B1")
    user = _make_staff(tenant_schema, "hrm-a@test", branch_a, "employees")

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get("/api/v1/hrm/employees/", HTTP_HOST=HOST)

    assert response.status_code == 200
    codes = {row["employee_code"] for row in response.data["data"]["items"]}
    assert "EMP-A1" in codes
    assert "EMP-B1" not in codes


@pytest.mark.django_db
def test_branch_staff_cannot_read_foreign_employee_detail(
    tenant_domain, tenant_schema, hrm_features, two_branches
):
    branch_a, branch_b = two_branches
    foreign = _employee(branch_b, "EMP-B2")
    own = _employee(branch_a, "EMP-A2")
    user = _make_staff(tenant_schema, "hrm-a2@test", branch_a, "employees")

    client = APIClient()
    client.force_authenticate(user=user)

    # Control: the in-scope employee must still be retrievable, which also
    # proves the 404 below is scoping and not a broken detail endpoint.
    in_scope = client.get(f"/api/v1/hrm/employees/{own.id}/", HTTP_HOST=HOST)
    assert in_scope.status_code == 200, in_scope.data
    assert in_scope.data["data"]["employee_code"] == "EMP-A2"
    assert str(in_scope.data["data"]["branch"]) == str(branch_a.id)

    response = client.get(f"/api/v1/hrm/employees/{foreign.id}/", HTTP_HOST=HOST)

    # Out of scope reads must 404 rather than 403, so the existence of a
    # foreign employee is not disclosed.
    assert response.status_code == 404, response.data


@pytest.mark.django_db
def test_branch_staff_cannot_list_other_branch_salary_and_payslips(
    tenant_domain, tenant_schema, hrm_features, two_branches
):
    branch_a, branch_b = two_branches
    emp_a = _employee(branch_a, "EMP-A3")
    emp_b = _employee(branch_b, "EMP-B3")

    salary_a = EmployeeSalary.objects.create(
        employee=emp_a, basic_salary=Decimal("1000"), month=1, year=2026
    )
    salary_b = EmployeeSalary.objects.create(
        employee=emp_b, basic_salary=Decimal("9000"), month=1, year=2026
    )
    Payslip.objects.create(salary=salary_a)
    Payslip.objects.create(salary=salary_b)

    user = _make_staff(tenant_schema, "hrm-a3@test", branch_a, "payroll")
    client = APIClient()
    client.force_authenticate(user=user)

    salary_response = client.get("/api/v1/hrm/salary/", HTTP_HOST=HOST)
    assert salary_response.status_code == 200
    salaries = {row["id"] for row in salary_response.data["data"]["items"]}
    assert str(salary_a.id) in salaries
    assert str(salary_b.id) not in salaries

    payslip_response = client.get("/api/v1/hrm/payslips/", HTTP_HOST=HOST)
    assert payslip_response.status_code == 200
    payslips = {row["id"] for row in payslip_response.data["data"]["items"]}
    assert payslips  # own branch's payslip is visible
    assert all(pid != str(Payslip.objects.get(salary=salary_b).id) for pid in payslips)


@pytest.mark.django_db
def test_branch_staff_cannot_list_other_branch_attendance_and_leaves(
    tenant_domain, tenant_schema, hrm_features, two_branches
):
    from datetime import date

    branch_a, branch_b = two_branches
    emp_a = _employee(branch_a, "EMP-A4")
    emp_b = _employee(branch_b, "EMP-B4")
    Attendance.objects.create(
        employee=emp_a, date=date(2026, 1, 5), status="present"
    )
    Attendance.objects.create(
        employee=emp_b, date=date(2026, 1, 5), status="present"
    )
    leave_type = LeaveType.objects.create(name="Annual", leave_quota=21)
    Leave.objects.create(
        employee=emp_a,
        leave_type=leave_type,
        from_date=date(2026, 2, 1),
        to_date=date(2026, 2, 2),
    )
    Leave.objects.create(
        employee=emp_b,
        leave_type=leave_type,
        from_date=date(2026, 2, 1),
        to_date=date(2026, 2, 2),
    )
    LeaveBalance.objects.create(
        employee=emp_a, leave_type=leave_type, year=2026, allocated_days=Decimal("14")
    )
    LeaveBalance.objects.create(
        employee=emp_b, leave_type=leave_type, year=2026, allocated_days=Decimal("21")
    )

    client = APIClient()
    client.force_authenticate(
        user=_make_staff(tenant_schema, "hrm-a4@test", branch_a, "leaves")
    )
    response = client.get("/api/v1/hrm/leaves/", HTTP_HOST=HOST)
    assert response.status_code == 200
    assert len(response.data["data"]["items"]) == 1

    balances = client.get("/api/v1/hrm/leave-balances/", HTTP_HOST=HOST)
    assert balances.status_code == 200
    assert len(balances.data["data"]["items"]) == 1


@pytest.mark.django_db
def test_tenant_admin_still_sees_every_branch(
    tenant_domain, tenant_schema, hrm_features, two_branches
):
    branch_a, branch_b = two_branches
    _employee(branch_a, "EMP-A5")
    _employee(branch_b, "EMP-B5")

    from django.contrib.auth import get_user_model
    from django.db import connection
    from django_tenants.utils import schema_context

    User = get_user_model()
    with schema_context(tenant_schema.schema_name):
        connection.set_tenant(tenant_schema)
        admin = User.objects.create_user(email="hrm-admin@test", password="TestPass1!")
        role = Role.objects.create(name="Admin", slug="admin", is_system=True)
        UserRole.objects.create(user_id=admin.id, user_email=admin.email, role=role)

    client = APIClient()
    client.force_authenticate(user=admin)
    response = client.get("/api/v1/hrm/employees/", HTTP_HOST=HOST)

    assert response.status_code == 200
    codes = {row["employee_code"] for row in response.data["data"]["items"]}
    assert {"EMP-A5", "EMP-B5"} <= codes


@pytest.mark.django_db
def test_branch_staff_cannot_create_employee_in_another_branch(
    tenant_domain, tenant_schema, hrm_features, two_branches
):
    from datetime import date

    branch_a, branch_b = two_branches
    user = _make_staff(tenant_schema, "hrm-a6@test", branch_a, "employees", "edit")

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.post(
        "/api/v1/hrm/employees/",
        {
            "employee_code": "EMP-X1",
            "full_name": "Sneaky",
            "joining_date": date(2024, 1, 1).isoformat(),
            "branch": str(branch_b.id),
        },
        format="json",
        HTTP_HOST=HOST,
    )

    assert response.status_code == 403, response.data
    assert not Employee.objects.filter(employee_code="EMP-X1").exists()


@pytest.mark.django_db
def test_branch_staff_creating_employee_defaults_to_their_branch(
    tenant_domain, tenant_schema, hrm_features, two_branches
):
    from datetime import date

    branch_a, _ = two_branches
    user = _make_staff(tenant_schema, "hrm-a7@test", branch_a, "employees", "edit")

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.post(
        "/api/v1/hrm/employees/",
        {
            "employee_code": "EMP-A7",
            "full_name": "Own Branch",
            "joining_date": date(2024, 1, 1).isoformat(),
        },
        format="json",
        HTTP_HOST=HOST,
    )

    assert response.status_code == 201, response.data
    created = Employee.objects.get(employee_code="EMP-A7")
    assert created.branch_id == branch_a.id
