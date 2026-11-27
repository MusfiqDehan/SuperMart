"""API tests for product packages and POS scan."""

import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_package_list_create(tenant_domain, tenant_admin, package_setup):
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        "/api/v1/inventory/packages/", HTTP_HOST="test-tenant.localhost"
    )
    assert response.status_code == 200
    assert response.data["success"] is True
    assert len(response.data["data"]["items"]) >= 1


@pytest.mark.django_db
def test_pos_scan_package(tenant_domain, branch_manager_user, package_setup):
    user, branch = branch_manager_user
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        f"/api/v1/pos/products/scan/?branch={branch.id}&code=PKG-SB-001",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    data = response.data["data"]
    assert data["entity_type"] == "package"
    assert data["package_id"] == str(package_setup["package"].id)
    assert data["unit_quantity"] == 20


@pytest.mark.django_db
def test_pos_barcode_query_param(tenant_domain, branch_manager_user, package_setup):
    user, branch = branch_manager_user
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        f"/api/v1/pos/products/?branch={branch.id}&barcode=PKG-SB-001",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    rows = response.data["data"]
    assert len(rows) == 1
    assert rows[0]["entity_type"] == "package"


@pytest.mark.django_db
def test_barcode_resolve_inventory(tenant_domain, tenant_admin, package_setup):
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        "/api/v1/inventory/barcodes/resolve/?code=PROD-SB-001",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert response.data["data"]["entity_type"] == "product"
