"""Platform tenant and feature API tests."""

import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_platform_tenant_list_requires_auth(public_schema):
    client = APIClient()
    response = client.get("/api/v1/platform-owner/tenants/", HTTP_HOST="localhost")
    assert response.status_code in (401, 403)


@pytest.mark.django_db
def test_platform_tenant_list(public_schema, platform_auth_client, tenant):
    response = platform_auth_client.get(
        "/api/v1/platform-owner/tenants/",
        HTTP_HOST="localhost",
    )
    assert response.status_code == 200
    assert response.data["success"] is True


@pytest.mark.django_db
def test_platform_feature_list(public_schema, platform_auth_client):
    response = platform_auth_client.get(
        "/api/v1/platform-owner/features/",
        HTTP_HOST="localhost",
    )
    assert response.status_code == 200


@pytest.mark.django_db
def test_platform_tenant_feature_overrides_get(
    public_schema, platform_auth_client, tenant
):
    tenant.features = {"pos.offline": True}
    tenant.landing_page_enabled = True
    tenant.save(update_fields=["features", "landing_page_enabled"])

    response = platform_auth_client.get(
        f"/api/v1/platform-owner/tenants/{tenant.id}/features/",
        HTTP_HOST="localhost",
    )
    assert response.status_code == 200
    assert response.data["data"]["features"] == {"pos.offline": True}
    assert response.data["data"]["platform_flags"]["landing_page"] is True


@pytest.mark.django_db
def test_platform_tenant_feature_overrides_patch(
    public_schema, platform_auth_client, tenant
):
    tenant.features = {}
    tenant.landing_page_enabled = False
    tenant.save(update_fields=["features", "landing_page_enabled"])

    response = platform_auth_client.patch(
        f"/api/v1/platform-owner/tenants/{tenant.id}/features/",
        {"features": {"dashboard": True, "landing_page": True}},
        format="json",
        HTTP_HOST="localhost",
    )
    assert response.status_code == 200
    assert response.data["data"]["features"] == {"dashboard": True}
    assert response.data["data"]["platform_flags"]["landing_page"] is True
    tenant.refresh_from_db()
    assert tenant.features == {"dashboard": True}
    assert tenant.landing_page_enabled is True


@pytest.mark.django_db
def test_platform_feature_creation_is_disabled(public_schema, platform_auth_client):
    response = platform_auth_client.post(
        "/api/v1/platform-owner/features/",
        {"key": "dynamic_fake_feature", "name": "Fake"},
        format="json",
        HTTP_HOST="localhost",
    )
    assert response.status_code == 405


@pytest.mark.django_db
def test_platform_tenant_feature_override_rejects_unknown_and_supports_reset(
    public_schema, platform_auth_client, tenant
):
    bad = platform_auth_client.patch(
        f"/api/v1/platform-owner/tenants/{tenant.id}/features/",
        {"features": {"not_a_canonical_feature": True}},
        format="json",
        HTTP_HOST="localhost",
    )
    assert bad.status_code == 400

    enable_res = platform_auth_client.patch(
        f"/api/v1/platform-owner/tenants/{tenant.id}/features/",
        {"features": {"warehouses": False, "payroll": {"enabled": True, "force_enable": True}}},
        format="json",
        HTTP_HOST="localhost",
    )
    assert enable_res.status_code == 200
    assert "payroll" in enable_res.data["data"]["effective_features"]
    assert "warehouses" not in enable_res.data["data"]["effective_features"]

    reset_res = platform_auth_client.patch(
        f"/api/v1/platform-owner/tenants/{tenant.id}/features/",
        {"features": {"warehouses": None, "payroll": None}},
        format="json",
        HTTP_HOST="localhost",
    )
    assert reset_res.status_code == 200
    assert "warehouses" not in reset_res.data["data"]["overrides"]
    assert "payroll" not in reset_res.data["data"]["overrides"]


@pytest.mark.django_db
def test_platform_tenant_feature_overrides_not_found(
    public_schema, platform_auth_client
):
    import uuid

    response = platform_auth_client.get(
        f"/api/v1/platform-owner/tenants/{uuid.uuid4()}/features/",
        HTTP_HOST="localhost",
    )
    assert response.status_code == 404
