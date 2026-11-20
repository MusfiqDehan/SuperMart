"""Authorization tests for tenant payment gateway credentials.

Gateway rows hold live payment credentials. The view was previously gated on
`IsAuthenticated` alone, so any signed-in tenant user could read the gateway
list and, more seriously, overwrite or delete another configuration.
"""

import pytest
from rest_framework.test import APIClient

HOST = "test-tenant.localhost"
GATEWAY_URL = "/api/v1/billing/payments/gateways/"
SLUG = "stripe"


def _create_gateway():
    from apps.billing.models import TenantPaymentGateway

    return TenantPaymentGateway.objects.create(
        gateway_slug=SLUG,
        credentials={"secret_key": "sk_live_do_not_leak"},
        is_sandbox=True,
        is_active=True,
    )


def _make_admin(tenant_schema):
    from django.contrib.auth import get_user_model
    from django_tenants.utils import schema_context

    from apps.access.models import Role, UserRole

    User = get_user_model()
    with schema_context(tenant_schema.schema_name):
        admin = User.objects.create_user(
            email="gw-admin@test.com", password="TestPass1!", full_name="GW Admin"
        )
        role = Role.objects.create(name="Admin", slug="admin", is_system=True)
        UserRole.objects.create(user_id=admin.id, user_email=admin.email, role=role)
    return admin


@pytest.mark.django_db
def test_tenant_gateway_read_denied_for_non_admin(
    tenant, tenant_domain, tenant_schema, tenant_user
):
    _create_gateway()

    client = APIClient()
    client.force_authenticate(user=tenant_user)
    response = client.get(GATEWAY_URL, HTTP_HOST=HOST)

    assert response.status_code == 403
    assert response.data["success"] is False


@pytest.mark.django_db
def test_tenant_gateway_write_denied_for_non_admin(
    tenant, tenant_domain, tenant_schema, tenant_user
):
    gateway = _create_gateway()

    client = APIClient()
    client.force_authenticate(user=tenant_user)
    response = client.post(
        f"{GATEWAY_URL}{SLUG}/",
        {"credentials": {"secret_key": "sk_live_attacker"}, "is_active": True},
        format="json",
        HTTP_HOST=HOST,
    )

    assert response.status_code == 403
    gateway.refresh_from_db()
    assert gateway.credentials["secret_key"] == "sk_live_do_not_leak"


@pytest.mark.django_db
def test_tenant_gateway_delete_denied_for_non_admin(
    tenant, tenant_domain, tenant_schema, tenant_user
):
    gateway = _create_gateway()

    client = APIClient()
    client.force_authenticate(user=tenant_user)
    response = client.delete(f"{GATEWAY_URL}{SLUG}/", HTTP_HOST=HOST)

    assert response.status_code == 403
    assert gateway.__class__.objects.filter(pk=gateway.pk).exists()


@pytest.mark.django_db
def test_tenant_gateway_allowed_for_admin(
    tenant, tenant_domain, tenant_schema, public_schema
):
    _create_gateway()
    admin = _make_admin(tenant_schema)

    client = APIClient()
    client.force_authenticate(user=admin)
    response = client.get(GATEWAY_URL, HTTP_HOST=HOST)

    assert response.status_code == 200
    assert response.data["success"] is True


@pytest.mark.django_db
def test_tenant_gateway_write_allowed_for_admin(
    tenant, tenant_domain, tenant_schema, public_schema
):
    gateway = _create_gateway()
    admin = _make_admin(tenant_schema)

    client = APIClient()
    client.force_authenticate(user=admin)
    response = client.post(
        f"{GATEWAY_URL}{SLUG}/",
        {
            # The slug is taken from the URL, so the write serializer ignores it.
            "credentials": {"secret_key": "sk_live_rotated"},
            "is_active": True,
        },
        format="json",
        HTTP_HOST=HOST,
    )

    assert response.status_code in (200, 201), response.data
    gateway.refresh_from_db()
    assert gateway.credentials["secret_key"] == "sk_live_rotated"


@pytest.mark.django_db
def test_gateway_credentials_are_never_returned_on_read(
    tenant, tenant_domain, tenant_schema, public_schema
):
    """Even an admin must not read the secret back out of the read serializer."""
    _create_gateway()
    admin = _make_admin(tenant_schema)

    client = APIClient()
    client.force_authenticate(user=admin)
    response = client.get(GATEWAY_URL, HTTP_HOST=HOST)

    assert response.status_code == 200
    payload = response.data["data"]
    rows = payload if isinstance(payload, list) else [payload]
    for row in rows:
        assert "credentials" not in row
