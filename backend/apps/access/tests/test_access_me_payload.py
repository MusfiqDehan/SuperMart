"""Tests for the `GET /api/v1/access/me/` payload contract.

The `permissions` map used to be `{}` for every tenant admin, because the admin
bypass lived only in `get_user_permission_level`. Any client that gates on
`permissions.<key>` without first branching on `is_tenant_admin` therefore locked
the tenant owner out of every screen — the desktop POS client, which requires
`pos` >= `edit`, was doing exactly that.
"""

import pytest
from django.db import connection
from django_tenants.utils import schema_context
from rest_framework.test import APIClient

from apps.tenancy.models import Tenant

HOST = "localhost"


def _authenticate(user, tenant):
    from apps.tenancy.models import Tenant
    from rest_framework_simplejwt.tokens import RefreshToken

    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        refresh = RefreshToken.for_user(user)
        refresh["tenant_schema"] = tenant.schema_name
        access = str(refresh.access_token)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return client


def _enable_features(tenant, keys):
    """Set the tenant's package entitlements.

    `Tenant` is a SHARED app, so the row lives in the public schema — querying
    it under the tenant's own schema raises DoesNotExist.
    """
    from django_tenants.utils import get_public_schema_name

    from apps.tenancy.services.features import set_tenant_features

    with schema_context(get_public_schema_name()):
        refreshed = Tenant.objects.get(pk=tenant.pk)
        set_tenant_features(refreshed, set(keys))


def _make_admin(tenant):
    from django.contrib.auth import get_user_model

    from apps.access.models import Role, UserRole

    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        user = User.objects.create_user(
            email="me-admin@test.com", password="TestPass1!", full_name="Owner"
        )
        role = Role.objects.create(name="Admin", slug="admin", is_system=True)
        UserRole.objects.create(user_id=user.id, user_email=user.email, role=role)
    return user


def _make_scoped_user(tenant, email="me-cashier@test.com", feature_key="pos", level="edit"):
    from django.contrib.auth import get_user_model

    from apps.access.models import Role, RolePermission, UserRole
    from apps.branch.models import Branch

    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        user = User.objects.create_user(
            email=email, password="TestPass1!", full_name="Cashier"
        )
        role = Role.objects.create(name="Cashier", slug="cashier", is_system=False)
        RolePermission.objects.create(
            role=role, feature_key=feature_key, permission_level=level
        )
        branch = Branch.objects.create(name="Me Branch", code="MEB")
        UserRole.objects.create(
            user_id=user.id, user_email=user.email, role=role, branch=branch
        )
    return user


@pytest.mark.django_db
def test_tenant_admin_permission_map_is_populated(
    tenant, tenant_domain, tenant_schema
):
    """The owner must not be reported as having no permissions at all."""
    _enable_features(tenant, {"pos", "products", "inventory", "dashboard"})
    admin = _make_admin(tenant)
    client = _authenticate(admin, tenant)

    response = client.get("/api/v1/access/me/", HTTP_HOST=HOST)

    assert response.status_code == 200
    data = response.data["data"]
    assert data["is_tenant_admin"] is True
    assert data["permissions"], "admin permissions map must not be empty"
    assert data["permissions"]["pos"] == "full"
    assert data["permissions"]["products"] == "full"


@pytest.mark.django_db
def test_admin_map_excludes_package_excluded_features(
    tenant, tenant_domain, tenant_schema
):
    """Package gating runs before the admin bypass, so excluded keys must not
    be advertised as granted — a client would render a menu that 403s."""
    _enable_features(tenant, {"pos"})
    admin = _make_admin(tenant)
    client = _authenticate(admin, tenant)

    response = client.get("/api/v1/access/me/", HTTP_HOST=HOST)

    assert response.status_code == 200
    data = response.data["data"]
    assert data["permissions"]["pos"] == "full"
    assert "payroll" not in data["permissions"]
    assert "payroll" not in data["enabled_features"]


@pytest.mark.django_db
def test_non_admin_permission_map_unchanged(
    tenant, tenant_domain, tenant_schema
):
    """Scoped non-admins must still report only their actual grants."""
    _enable_features(tenant, {"pos", "products"})
    user = _make_scoped_user(tenant, feature_key="pos", level="edit")
    client = _authenticate(user, tenant)

    response = client.get("/api/v1/access/me/", HTTP_HOST=HOST)

    assert response.status_code == 200
    data = response.data["data"]
    assert data["is_tenant_admin"] is False
    assert data["permissions"] == {"pos": "edit"}
    assert data["role_slugs"] == ["cashier"]


@pytest.mark.django_db
def test_admin_map_never_empty_even_without_package_record(
    tenant, tenant_domain, tenant_schema
):
    """An unreadable/empty package must not read as 'no access'."""
    _enable_features(tenant, set())
    admin = _make_admin(tenant)
    client = _authenticate(admin, tenant)

    response = client.get("/api/v1/access/me/", HTTP_HOST=HOST)

    assert response.status_code == 200
    data = response.data["data"]
    assert data["is_tenant_admin"] is True
    assert data["permissions"]
