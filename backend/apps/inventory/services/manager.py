from __future__ import annotations

from django.db import transaction

from apps.access.models import Role, UserRole
from apps.inventory.models import Warehouse


class WarehouseManagerError(ValueError):
    pass


def validate_warehouse_manager_user(
    user, *, warehouse: Warehouse | None = None
) -> None:
    del warehouse
    if user is None:
        raise WarehouseManagerError("Manager user is required.")


@transaction.atomic
def assign_warehouse_manager(warehouse: Warehouse, user) -> Warehouse:
    validate_warehouse_manager_user(user, warehouse=warehouse)
    role = Role.objects.filter(slug="warehouse_manager", is_system=True).first()
    if role is None:
        raise WarehouseManagerError("warehouse_manager system role is not seeded.")

    UserRole.objects.filter(
        role=role,
        warehouse=warehouse,
    ).exclude(user_id=user.id).delete()

    UserRole.objects.update_or_create(
        user_id=user.id,
        role=role,
        defaults={
            "user_email": getattr(user, "email", "") or "",
            "warehouse": warehouse,
            "branch": None,
        },
    )
    warehouse.manager = user
    warehouse.save(update_fields=["manager", "updated_at"])
    return warehouse
