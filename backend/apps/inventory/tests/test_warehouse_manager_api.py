"""API tests for warehouse manager assignment."""

import pytest
from rest_framework.test import APIClient

from apps.access.models import Role, UserRole
from apps.inventory.models import Warehouse


@pytest.mark.django_db
def test_assign_warehouse_manager_api(tenant_domain, tenant_admin, tenant_schema):
    from django.contrib.auth import get_user_model

    User = get_user_model()
    Role.objects.create(
        name="Warehouse Manager", slug="warehouse_manager", is_system=True
    )
    warehouse = Warehouse.objects.create(name="Central", code="CENT")
    manager = User.objects.create_user(email="whmgr@test.com", password="TestPass1!")

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.post(
        f"/api/v1/inventory/warehouses/{warehouse.id}/assign-manager/",
        {"user_id": str(manager.id)},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert response.data["success"] is True

    warehouse.refresh_from_db()
    assert warehouse.manager_id == manager.id
    assignment = UserRole.objects.get(
        user_id=manager.id, role__slug="warehouse_manager"
    )
    assert assignment.warehouse_id == warehouse.id
