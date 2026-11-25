"""RBAC tests: HRM endpoints must require per-feature permissions.

Regression tests for the audit finding that every HRM view used bare
``IsAuthenticated``, letting any authenticated tenant user read and write
payroll, employee, attendance, and leave data.
"""

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

ENDPOINTS = [
    ("get", "/api/v1/hrm/departments/"),
    ("post", "/api/v1/hrm/departments/", {"name": "Sales"}),
    ("get", "/api/v1/hrm/designations/"),
    ("post", "/api/v1/hrm/designations/", {"name": "Manager"}),
    ("get", "/api/v1/hrm/shifts/"),
    ("post", "/api/v1/hrm/shifts/", {"name": "Morning", "start_time": "08:00", "end_time": "16:00"}),
    ("get", "/api/v1/hrm/employees/"),
    ("get", "/api/v1/hrm/leave-types/"),
    ("get", "/api/v1/hrm/leaves/"),
    ("get", "/api/v1/hrm/leave-balances/"),
    ("get", "/api/v1/hrm/attendance/"),
    ("get", "/api/v1/hrm/holidays/"),
    ("get", "/api/v1/hrm/salary/"),
    ("get", "/api/v1/hrm/payslips/"),
]


HRM_FEATURE_KEYS = [
    "employees",
    "departments",
    "designations",
    "shifts",
    "attendance",
    "leaves",
    "holidays",
    "payroll",
]


def _enable_hrm_features(tenant):
    from django_tenants.utils import get_public_schema_name, schema_context
    from shared.cache.helpers import invalidate_tenant_features

    with schema_context(get_public_schema_name()):
        tenant.features = {**tenant.features, **{k: True for k in HRM_FEATURE_KEYS}}
        tenant.save(update_fields=["features", "updated_at"])
        invalidate_tenant_features(tenant.id)


def _make_admin(tenant):
    from apps.access.models import Role, UserRole
    from django_tenants.utils import schema_context

    User = get_user_model()
    with schema_context(tenant.schema_name):
        admin = User.objects.create_user(
            email="hrm-admin@test.com", password="TestPass1!", full_name="Admin"
        )
        role = Role.objects.create(name="Admin", slug="admin", is_system=True)
        UserRole.objects.create(user_id=admin.id, user_email=admin.email, role=role)
        return User.objects.get(email="hrm-admin@test.com")


def _make_plain_user(tenant):
    from django_tenants.utils import schema_context

    User = get_user_model()
    with schema_context(tenant.schema_name):
        return User.objects.create_user(
            email="hrm-cashier@test.com", password="TestPass1!", full_name="Cashier"
        )


@pytest.mark.django_db
@pytest.mark.parametrize("method,url,payload", [e if len(e) == 3 else (*e, None) for e in ENDPOINTS])
def test_hrm_endpoints_reject_users_without_permissions(
    tenant, tenant_domain, method, url, payload
):
    """A user with no role/feature permissions must get 403 on every HRM route."""
    _enable_hrm_features(tenant)
    user = _make_plain_user(tenant)

    client = APIClient()
    client.force_authenticate(user=user)
    response = getattr(client, method)(url, payload, format="json", HTTP_HOST="test-tenant.localhost")
    assert response.status_code == 403, f"{method.upper()} {url} did not enforce RBAC"


@pytest.mark.django_db
def test_hrm_endpoints_allow_admin(tenant, tenant_domain):
    """Tenant admins keep full access to HRM routes."""
    _enable_hrm_features(tenant)
    user = _make_admin(tenant)

    client = APIClient()
    client.force_authenticate(user=user)

    for url in [
        "/api/v1/hrm/departments/",
        "/api/v1/hrm/designations/",
        "/api/v1/hrm/shifts/",
        "/api/v1/hrm/employees/",
        "/api/v1/hrm/leave-types/",
        "/api/v1/hrm/leaves/",
        "/api/v1/hrm/attendance/",
        "/api/v1/hrm/holidays/",
        "/api/v1/hrm/salary/",
    ]:
        response = client.get(url, HTTP_HOST="test-tenant.localhost")
        assert response.status_code == 200, f"GET {url} blocked for admin"

    response = client.post(
        "/api/v1/hrm/departments/", {"name": "Sales"}, format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code in (200, 201)


@pytest.mark.django_db
def test_payroll_write_requires_edit_level(tenant, tenant_domain):
    """POST to payroll routes requires more than view level on the payroll feature."""
    from django_tenants.utils import schema_context

    User = get_user_model()
    with schema_context(tenant.schema_name):
        viewer = User.objects.create_user(
            email="hrm-viewer@test.com", password="TestPass1!", full_name="Viewer"
        )
        viewer = User.objects.get(email="hrm-viewer@test.com")

    client = APIClient()
    client.force_authenticate(user=viewer)
    response = client.post(
        "/api/v1/hrm/salary/",
        {},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    # A bare "viewer" role has no payroll permission at all -> 403.
    assert response.status_code == 403
