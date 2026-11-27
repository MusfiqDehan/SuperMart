"""API tests for POS configuration (singleton + branch override)."""

import pytest
from rest_framework.test import APIClient

from apps.inventory.models import POSBranchConfig, POSConfig


@pytest.mark.django_db
def test_pos_config_default_singleton_lazy_created(tenant_domain, tenant_admin):
    assert not POSConfig.objects.exists()
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        "/api/v1/pos/config/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    data = response.data["data"]
    assert data["tax_rate"] == "0.1200"
    assert data["tax_enabled"] is True
    assert data["loyalty_enabled"] is True
    assert POSConfig.objects.filter().count() == 1


@pytest.mark.django_db
def test_pos_config_branch_override_wins(
    tenant_domain, tenant_admin, branch_manager_user
):
    _, branch = branch_manager_user
    base = POSConfig.objects.create()
    POSBranchConfig.objects.create(branch=branch, tax_rate=0.05)

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/config/?branch={branch.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    data = response.data["data"]
    assert data["tax_rate"] == "0.0500"
    # non-overridden fields fall back to base
    assert data["loyalty_enabled"] == base.loyalty_enabled
    assert data["currency"] == base.currency


@pytest.mark.django_db
def test_pos_config_branch_user_reads_own_effective(
    tenant_domain, tenant_schema, branch_manager_user
):
    user, branch = branch_manager_user
    POSConfig.objects.create(tax_rate=0.12)
    POSBranchConfig.objects.create(branch=branch, tax_rate=0.07)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        f"/api/v1/pos/config/?branch={branch.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert response.data["data"]["tax_rate"] == "0.0700"


@pytest.mark.django_db
def test_pos_config_branch_user_foreign_branch_denied(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    user, _branch = branch_manager_user
    POSConfig.objects.create()

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        f"/api/v1/pos/config/?branch={second_branch.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_pos_config_patch_base_tenant_admin(tenant_domain, tenant_admin):
    POSConfig.objects.create()
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.patch(
        "/api/v1/pos/config/",
        {"tax_rate": "0.15", "currency": "BDT"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    base = POSConfig.objects.get()
    assert str(base.tax_rate) == "0.1500"
    assert base.currency == "BDT"


@pytest.mark.django_db
def test_pos_config_patch_base_branch_user_denied(
    tenant_domain, tenant_schema, branch_manager_user
):
    user, _branch = branch_manager_user
    POSConfig.objects.create()
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.patch(
        "/api/v1/pos/config/",
        {"tax_rate": "0.20"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_pos_config_patch_branch_override_own(
    tenant_domain, tenant_schema, branch_manager_user
):
    user, branch = branch_manager_user
    POSConfig.objects.create()
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.patch(
        f"/api/v1/pos/config/?branch={branch.id}",
        {"tax_rate": "0.05"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    override = POSBranchConfig.objects.get(branch=branch)
    assert str(override.tax_rate) == "0.0500"
    assert response.data["data"]["tax_rate"] == "0.0500"


@pytest.mark.django_db
def test_pos_config_patch_branch_override_foreign_denied(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    user, _branch = branch_manager_user
    POSConfig.objects.create()
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.patch(
        f"/api/v1/pos/config/?branch={second_branch.id}",
        {"tax_rate": "0.05"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403
    assert not POSBranchConfig.objects.filter(branch=second_branch).exists()


@pytest.mark.django_db
def test_pos_config_scan_sound_enabled_default_and_override(
    tenant_domain, tenant_admin, branch_manager_user
):
    _, branch = branch_manager_user
    POSConfig.objects.create(scan_sound_enabled=True)
    POSBranchConfig.objects.create(branch=branch, scan_sound_enabled=False)

    client = APIClient()
    client.force_authenticate(user=tenant_admin)

    base_response = client.get(
        "/api/v1/pos/config/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert base_response.status_code == 200
    assert base_response.data["data"]["scan_sound_enabled"] is True

    branch_response = client.get(
        f"/api/v1/pos/config/?branch={branch.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert branch_response.status_code == 200
    assert branch_response.data["data"]["scan_sound_enabled"] is False


@pytest.mark.django_db
def test_pos_config_patch_scan_sound_enabled(tenant_domain, tenant_admin):
    POSConfig.objects.create()
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.patch(
        "/api/v1/pos/config/",
        {"scan_sound_enabled": False},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert response.data["data"]["scan_sound_enabled"] is False
    assert POSConfig.objects.get().scan_sound_enabled is False


@pytest.mark.django_db
def test_pos_config_anonymous_denied(tenant_domain):
    client = APIClient()
    response = client.get(
        "/api/v1/pos/config/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code in (401, 403)
