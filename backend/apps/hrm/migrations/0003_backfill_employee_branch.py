"""Backfill a branch onto existing employees.

HRM had no branch dimension, so every employee row was tenant-wide. Employees
are attached to their own `UserRole` branch where one exists, and otherwise to
the tenant's primary branch, so the new branch scoping in the HRM views does not
silently hide every existing record.
"""

from django.db import migrations


def _primary_branch(branch_model):
    return (
        branch_model.objects.filter(is_headquarters=True)
        .order_by("created_at", "id")
        .first()
        or branch_model.objects.order_by("created_at", "id").first()
    )


def forwards(apps, schema_editor):
    Employee = apps.get_model("hrm", "Employee")
    UserRole = apps.get_model("access", "UserRole")
    Branch = apps.get_model("branch", "Branch")

    primary = _primary_branch(Branch)
    fallback_id = primary.id if primary is not None else None

    unscoped = Employee.objects.filter(branch=None).select_related("user")
    for employee in unscoped:
        branch_id = None
        if employee.user_id is not None:
            branch_id = (
                UserRole.objects.filter(user_id=employee.user_id)
                .exclude(branch=None)
                .values_list("branch_id", flat=True)
                .first()
            )
        if branch_id is None:
            branch_id = fallback_id
        if branch_id is not None:
            employee.branch_id = branch_id
            employee.save(update_fields=["branch"])


def backwards(apps, schema_editor):
    Employee = apps.get_model("hrm", "Employee")
    Employee.objects.update(branch=None)


class Migration(migrations.Migration):

    dependencies = [
        ("access", "0001_initial"),
        ("branch", "0003_alter_branch_options_branch_address_branch_capacity_and_more"),
        ("hrm", "0002_employee_branch_employee_idx_hrm_emp_branch"),
    ]

    operations = [migrations.RunPython(forwards, backwards)]
