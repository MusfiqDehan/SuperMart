"""API tests for public tenant landing page."""

import pytest
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework.test import APIClient

from apps.tenancy.models import Domain


@pytest.mark.django_db
def test_public_landing_enabled_returns_payload(tenant, tenant_domain, public_schema):
    tenant.landing_page_enabled = True
    tenant.metadata = {
        "landing_page": {
            "headline": "Welcome",
            "description": "Shop with us",
        }
    }
    tenant.save(update_fields=["landing_page_enabled", "metadata"])

    client = APIClient()
    response = client.get(
        "/api/v1/tenancy/public/landing/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    data = response.data["data"]
    assert data["name"] == "Test Tenant"
    assert data["landing_page"]["headline"] == "Welcome"


@pytest.mark.django_db
def test_public_landing_disabled_returns_403(tenant, tenant_domain, public_schema):
    tenant.landing_page_enabled = False
    tenant.save(update_fields=["landing_page_enabled"])

    client = APIClient()
    response = client.get(
        "/api/v1/tenancy/public/landing/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_public_landing_suspended_tenant_returns_403(
    tenant, tenant_domain, public_schema
):
    tenant.landing_page_enabled = True
    tenant.status = "suspended"
    tenant.save(update_fields=["landing_page_enabled", "status"])

    client = APIClient()
    response = client.get(
        "/api/v1/tenancy/public/landing/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_public_landing_apex_host_returns_404(public_schema):
    client = APIClient()
    response = client.get(
        "/api/v1/tenancy/public/landing/",
        HTTP_HOST="localhost",
    )
    assert response.status_code == 404


@pytest.mark.django_db
def test_public_landing_custom_domain(tenant, tenant_domain, public_schema):
    tenant.landing_page_enabled = True
    tenant.save(update_fields=["landing_page_enabled"])
    with schema_context(get_public_schema_name()):
        Domain.objects.create(
            domain="shop.test-tenant.localhost",
            tenant=tenant,
            is_primary=False,
        )

    client = APIClient()
    response = client.get(
        "/api/v1/tenancy/public/landing/",
        HTTP_HOST="shop.test-tenant.localhost",
    )
    assert response.status_code == 200
    assert response.data["data"]["name"] == "Test Tenant"
