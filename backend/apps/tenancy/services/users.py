from __future__ import annotations

from uuid import UUID

from django.contrib.auth import get_user_model
from django.db import connection, transaction

from apps.access.models import Role, UserRole
from apps.access.services.scoping import validate_role_scope
from shared.cache.helpers import invalidate_user_permissions
from shared.tenancy.helpers import is_tenant_admin_user

User = get_user_model()


class TenantUserService:
    @staticmethod
    def queryset(*, include_inactive: bool = False):
        user_ids = UserRole.objects.values_list("user_id", flat=True).distinct()
        qs = User.objects.filter(id__in=user_ids)
        if not include_inactive:
            qs = qs.filter(is_active=True)
        return qs.order_by("full_name", "email")

    @staticmethod
    def get_tenant_user(user_id):
        user = User.objects.filter(pk=user_id).first()
        if user is None:
            return None
        if not UserRole.objects.filter(user_id=user.id).exists():
            return None
        return user

    @staticmethod
    def _count_active_admins(exclude_user_id=None) -> int:
        qs = UserRole.objects.filter(
            role__slug="admin",
            user_id__in=User.objects.filter(
                is_active=True, is_deleted=False
            ).values_list("id", flat=True),
        )
        if exclude_user_id:
            qs = qs.exclude(user_id=exclude_user_id)
        return qs.values("user_id").distinct().count()

    @classmethod
    def replace_roles(
        cls,
        *,
        actor,
        user,
        assignments: list[dict],
    ) -> list[dict]:
        normalized: list[tuple[str, str | None, str | None]] = []
        seen: set[tuple[str, str | None, str | None]] = set()
        for entry in assignments:
            role_slug = (entry.get("role_slug") or "").strip().lower()
            if not role_slug:
                raise ValueError("Each assignment requires role_slug.")
            branch_id = entry.get("branch_id")
            warehouse_id = entry.get("warehouse_id")
            branch_key = str(branch_id) if branch_id not in (None, "") else None
            warehouse_key = (
                str(warehouse_id) if warehouse_id not in (None, "") else None
            )
            scope_error = validate_role_scope(
                role_slug, branch_id=branch_key, warehouse_id=warehouse_key
            )
            if scope_error is not None:
                raise ValueError(scope_error)
            key = (role_slug, branch_key, warehouse_key)
            if key in seen:
                continue
            seen.add(key)
            normalized.append(key)

        if not normalized:
            raise ValueError("At least one role assignment is required.")

        role_slugs = [slug for slug, _, _ in normalized]
        if "admin" in role_slugs and not is_tenant_admin_user(actor):
            raise PermissionError("Only tenant admins can assign the admin role.")

        had_admin = UserRole.objects.filter(
            user_id=user.id, role__slug="admin"
        ).exists()
        if had_admin and not is_tenant_admin_user(actor):
            raise PermissionError("Only tenant admins can modify roles of a tenant admin.")

        roles = {r.slug: r for r in Role.objects.filter(slug__in=role_slugs)}
        if len(roles) != len(set(role_slugs)):
            raise ValueError("One or more role slugs are invalid.")

        from shared.tenancy.helpers import assert_actor_can_assign_scope

        branches: dict[str, object] = {}
        warehouses: dict[str, object] = {}
        for _, branch_key, warehouse_key in normalized:
            if branch_key is not None and branch_key not in branches:
                from apps.branch.models import Branch

                try:
                    branch_uuid = UUID(branch_key)
                except (TypeError, ValueError) as exc:
                    raise ValueError("Invalid branch_id in assignment.") from exc
                branch = Branch.objects.filter(pk=branch_uuid).first()
                if branch is None:
                    raise ValueError("Branch not found.")
                branches[branch_key] = branch
            if warehouse_key is not None and warehouse_key not in warehouses:
                from apps.inventory.models import Warehouse

                try:
                    warehouse_uuid = UUID(warehouse_key)
                except (TypeError, ValueError) as exc:
                    raise ValueError("Invalid warehouse_id in assignment.") from exc
                warehouse = Warehouse.objects.filter(pk=warehouse_uuid).first()
                if warehouse is None:
                    raise ValueError("Warehouse not found.")
                warehouses[warehouse_key] = warehouse

            assert_actor_can_assign_scope(
                actor,
                branch=branches.get(branch_key) if branch_key else None,
                warehouse=warehouses.get(warehouse_key) if warehouse_key else None,
            )

        is_self = actor.id == user.id
        will_have_admin = "admin" in role_slugs
        if is_self and had_admin and not will_have_admin:
            if cls._count_active_admins(exclude_user_id=user.id) == 0:
                raise ValueError("Cannot remove the last admin role.")

        actor_email = getattr(actor, "email", "") or ""
        with transaction.atomic():
            UserRole.objects.filter(user_id=user.id).delete()
            for role_slug, branch_key, warehouse_key in normalized:
                if role_slug == "branch_manager" and branch_key is not None:
                    from apps.branch.services.manager import assign_branch_manager

                    assign_branch_manager(branches[branch_key], user)
                elif role_slug == "warehouse_manager" and warehouse_key is not None:
                    from apps.inventory.services.manager import assign_warehouse_manager

                    assign_warehouse_manager(warehouses[warehouse_key], user)
                else:
                    branch = branches.get(branch_key) if branch_key else None
                    UserRole.objects.create(
                        user_id=user.id,
                        user_email=user.email or "",
                        role=roles[role_slug],
                        branch=branch,
                        warehouse=None,
                        assigned_by_email=actor_email,
                    )

        invalidate_user_permissions(connection.schema_name, user.id)
        return cls._role_assignments_for_user(user)

    @classmethod
    def deactivate(cls, *, actor, user) -> None:
        is_admin = UserRole.objects.filter(user_id=user.id, role__slug="admin").exists()
        if is_admin and not is_tenant_admin_user(actor):
            raise PermissionError("Only tenant admins can deactivate a tenant admin.")
        if is_admin and cls._count_active_admins(exclude_user_id=user.id) == 0:
            raise ValueError("Cannot deactivate the last active tenant admin.")

        user.is_active = False
        user.save(update_fields=["is_active", "updated_at"])
        invalidate_user_permissions(connection.schema_name, user.id)

    @classmethod
    def reactivate(cls, *, actor, user) -> None:
        del actor
        user.is_active = True
        user.save(update_fields=["is_active", "updated_at"])
        invalidate_user_permissions(connection.schema_name, user.id)

    @staticmethod
    def _role_assignments_for_user(user) -> list[dict]:
        rows = UserRole.objects.filter(user_id=user.id).select_related(
            "role", "branch", "warehouse"
        )
        return [
            {
                "role_slug": row.role.slug,
                "role_name": row.role.name,
                "branch_id": str(row.branch_id) if row.branch_id else None,
                "branch_name": row.branch.name if row.branch_id else None,
                "warehouse_id": str(row.warehouse_id) if row.warehouse_id else None,
                "warehouse_name": row.warehouse.name if row.warehouse_id else None,
                "assigned_at": row.created_at,
            }
            for row in rows
        ]

    @classmethod
    def serialize_user(cls, user) -> dict:
        assignments = cls._role_assignments_for_user(user)
        return {
            "id": str(user.id),
            "email": user.email,
            "phone": user.phone,
            "full_name": user.full_name,
            "is_active": user.is_active,
            "email_verified": user.email_verified,
            "role_assignments": assignments,
            "role_slugs": [a["role_slug"] for a in assignments],
            "last_login": user.last_login,
            "created_at": user.created_at,
        }
