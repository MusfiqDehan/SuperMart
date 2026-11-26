"""Backfill which branches each warehouse serves.

`Warehouse` had no relation to `Branch` at all, so a `warehouse_manager` could
not be scoped to anything. This derives the link from data that already exists:
branches holding stock rows in the warehouse, and the branch of any role
assignment pointing at it. Warehouses with no evidence are attached to the
tenant's primary branch so they remain usable rather than invisible.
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
    Warehouse = apps.get_model("inventory", "Warehouse")
    StockLevel = apps.get_model("inventory", "StockLevel")
    StockAdjustment = apps.get_model("inventory", "StockAdjustment")
    UserRole = apps.get_model("access", "UserRole")
    Branch = apps.get_model("branch", "Branch")

    for warehouse in Warehouse.objects.all():
        branches = set()

        # Branches that already hold stock rows in this warehouse.
        branches.update(
            StockLevel.objects.filter(warehouse=warehouse)
            .exclude(branch=None)
            .values_list("branch_id", flat=True)
        )
        branches.update(
            StockAdjustment.objects.filter(warehouse=warehouse)
            .exclude(branch=None)
            .values_list("branch_id", flat=True)
        )
        # Branches of the users assigned to manage this warehouse.
        branches.update(
            UserRole.objects.filter(warehouse=warehouse)
            .exclude(branch=None)
            .values_list("branch_id", flat=True)
        )

        if not branches:
            primary = _primary_branch(Branch)
            if primary is not None:
                branches.add(primary.id)

        if branches:
            warehouse.branches.set(list(branches))


def backwards(apps, schema_editor):
    Warehouse = apps.get_model("inventory", "Warehouse")
    for warehouse in Warehouse.objects.all():
        warehouse.branches.clear()


class Migration(migrations.Migration):

    dependencies = [
        ("access", "0001_initial"),
        ("branch", "0003_alter_branch_options_branch_address_branch_capacity_and_more"),
        ("inventory", "0017_warehouse_branches"),
    ]

    operations = [migrations.RunPython(forwards, backwards)]
