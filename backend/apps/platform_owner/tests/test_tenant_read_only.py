"""Tests for Platform Admin Tenant Read-Only mode toggle and global write enforcement."""

from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework.test import APIClient

from apps.access.models import Role, UserRole
from apps.tenancy.models import PlatformRole, PlatformUserRole, TenantAuditLog


def _make_platform_admin():
    User = get_user_model()
    with schema_context(get_public_schema_name()):
        return User.objects.create_superadmin(
            email="ro-platform-admin@example.com",
            password="StrongPassword123!",
        )


@pytest.mark.django_db
def test_platform_admin_can_toggle_tenant_read_only_and_block_all_mutations(
    tenant, tenant_domain, tenant_schema, public_schema
):
    platform_admin = _make_platform_admin()
    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        t_admin = User.objects.create_user(
            email="ro-tenant-admin@test.com",
            password="TestPassword1!",
            email_verified=True,
        )
        role, _ = Role.objects.get_or_create(
            slug="admin", defaults={"name": "Admin", "is_system": True}
        )
        UserRole.objects.get_or_create(
            user_id=t_admin.id, defaults={"user_email": t_admin.email, "role": role}
        )

    p_client = APIClient()
    p_client.force_authenticate(user=platform_admin)

    # 1. Enable read-only mode on tenant
    enable = p_client.post(
        f"/api/v1/platform-owner/tenants/{tenant.id}/read-only/",
        {"is_read_only": True},
        format="json",
        HTTP_HOST="localhost",
    )
    assert enable.status_code == 200
    assert enable.data["data"]["is_read_only"] is True

    with schema_context(get_public_schema_name()):
        assert TenantAuditLog.objects.filter(
            tenant=tenant, action="platform.tenant.read_only_enabled"
        ).exists()

    # 2. Tenant admin can still READ (GET /access/me/, GET /tenancy/settings/branding/, GET /inventory/products/)
    t_client = APIClient()
    t_client.force_authenticate(user=t_admin)

    me_res = t_client.get("/api/v1/access/me/", HTTP_HOST="test-tenant.localhost")
    assert me_res.status_code == 200
    assert me_res.data["data"]["is_read_only"] is True

    branding_get = t_client.get(
        "/api/v1/tenancy/settings/branding/", HTTP_HOST="test-tenant.localhost"
    )
    assert branding_get.status_code == 200

    # 3. ALL mutating operations (POST, PATCH, PUT, DELETE) on tenant endpoints return 403 TENANT_READ_ONLY
    patch_res = t_client.patch(
        "/api/v1/tenancy/settings/branding/",
        {"name": "Blocked Rename"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert patch_res.status_code == 403
    assert patch_res.json()["error_code"] == "TENANT_READ_ONLY"

    post_res = t_client.post(
        "/api/v1/inventory/categories/",
        {"name": "Blocked Category"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert post_res.status_code == 403
    assert post_res.json()["error_code"] == "TENANT_READ_ONLY"

    put_res = t_client.put(
        "/api/v1/tenancy/settings/branding/logo/",
        {},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert put_res.status_code == 403
    assert put_res.json()["error_code"] == "TENANT_READ_ONLY"

    del_res = t_client.delete(
        "/api/v1/tenancy/settings/branding/logo/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert del_res.status_code == 403
    assert del_res.json()["error_code"] == "TENANT_READ_ONLY"

    # 4. Auth login still works while read-only so users can sign in and view
    anon = APIClient()
    login_res = anon.post(
        "/api/v1/tenancy/auth/login/",
        {
            "email": "ro-tenant-admin@test.com",
            "password": "TestPassword1!",
            "domain": "test-tenant.localhost",
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert login_res.status_code == 200

    # 5. Disable read-only mode -> mutations immediately work again and access/me reflects False
    disable = p_client.post(
        f"/api/v1/platform-owner/tenants/{tenant.id}/read-only/",
        {"is_read_only": False},
        format="json",
        HTTP_HOST="localhost",
    )
    assert disable.status_code == 200
    assert disable.data["data"]["is_read_only"] is False

    me_after = t_client.get("/api/v1/access/me/", HTTP_HOST="test-tenant.localhost")
    assert me_after.status_code == 200
    assert me_after.data["data"]["is_read_only"] is False

    # Confirm middleware no longer returns TENANT_READ_ONLY
    cat_after = t_client.post(
        "/api/v1/inventory/categories/",
        {"name": "Allowed After Unlock"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert (
        cat_after.status_code != 403
        or cat_after.json().get("error_code") != "TENANT_READ_ONLY"
    )
