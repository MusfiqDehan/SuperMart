"""Tests for warehouse manager assignment and API."""

import pytest
from django.db import connection
from django_tenants.utils import schema_context

from apps.access.models import Role, UserRole
from apps.inventory.models import Warehouse
from apps.inventory.services.manager import assign_warehouse_manager


@pytest.mark.django_db
def test_assign_warehouse_manager_syncs_user_role_and_fk(tenant, tenant_schema):
    from django.contrib.auth import get_user_model

    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        Role.objects.create(
            name="Warehouse Manager", slug="warehouse_manager", is_system=True
        )
        warehouse = Warehouse.objects.create(name="Central", code="CENT")
        manager = User.objects.create_user(
            email="whmgr@test.com", password="TestPass1!"
        )

        assign_warehouse_manager(warehouse, manager)

        warehouse.refresh_from_db()
        assert warehouse.manager_id == manager.id
        assignment = UserRole.objects.get(
            user_id=manager.id, role__slug="warehouse_manager"
        )
        assert assignment.warehouse_id == warehouse.id
        assert assignment.branch_id is None


@pytest.mark.django_db
def test_assign_warehouse_manager_replaces_prior_manager(tenant, tenant_schema):
    from django.contrib.auth import get_user_model

    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        role = Role.objects.create(
            name="Warehouse Manager", slug="warehouse_manager", is_system=True
        )
        warehouse = Warehouse.objects.create(name="Central", code="CENT")
        first = User.objects.create_user(email="first@test.com", password="TestPass1!")
        second = User.objects.create_user(
            email="second@test.com", password="TestPass1!"
        )

        assign_warehouse_manager(warehouse, first)
        assign_warehouse_manager(warehouse, second)

        warehouse.refresh_from_db()
        assert warehouse.manager_id == second.id
        assert (
            UserRole.objects.filter(
                role=role, warehouse=warehouse, user_id=first.id
            ).exists()
            is False
        )
        assert (
            UserRole.objects.filter(
                role=role, warehouse=warehouse, user_id=second.id
            ).exists()
            is True
        )
