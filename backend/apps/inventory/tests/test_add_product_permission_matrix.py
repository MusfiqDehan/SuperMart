"""End-to-end guard for the add-product dropdown permission matrix.

The reported production bug: on the add-product screen some dropdowns populated
while others came back empty, seemingly at random, even for the tenant owner. The
cause was not randomness -- the eight dropdowns are fed by endpoints gated on three
different feature keys (`branches`, `inventory`, `products`), and the seeded trial
package was missing `inventory`, so exactly the warehouse and supplier dropdowns
403'd while the rest returned 200.

This exercises the real HTTP stack for a trial tenant admin so the matrix can never
silently regress again. It is the automated form of the manual curl matrix.
"""

from __future__ import annotations

import pytest
from django.core.management import call_command
from django.db import connection
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework.test import APIClient

from apps.access.models import Role, UserRole
from apps.billing.models import Package, SoftwareProduct, TenantProductSubscription

# Endpoints backing the add-product form, with the feature key each one enforces.
ADD_PRODUCT_ENDPOINTS = [
    ("/api/v1/branches/", "branches"),
    ("/api/v1/inventory/warehouses/", "inventory"),
    ("/api/v1/inventory/suppliers/", "inventory"),
    ("/api/v1/inventory/categories/", "products"),
    ("/api/v1/inventory/sub-categories/", "products"),
    ("/api/v1/inventory/brands/", "products"),
    ("/api/v1/inventory/units/", "products"),
    ("/api/v1/inventory/warranties/", "products"),
    ("/api/v1/inventory/variant-attributes/", "products"),
]


@pytest.fixture
def trial_tenant_admin(tenant, tenant_domain, tenant_user):
    """A tenant admin subscribed to the seeded free-trial package."""
    with schema_context(get_public_schema_name()):
        call_command("sync_features")
        call_command("seed_pos_catalog")

        product = SoftwareProduct.objects.get(slug="supermart-pos")
        package = Package.objects.get(slug="essential")
        TenantProductSubscription.objects.create(
            tenant=tenant,
            software_product=product,
            package=package,
            status=TenantProductSubscription.STATUS_TRIAL,
        )

    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        admin_role = Role.objects.create(name="Admin", slug="admin", is_system=True)
        UserRole.objects.create(
            user_id=tenant_user.id, user_email=tenant_user.email, role=admin_role
        )

    return tenant_user, tenant_domain


@pytest.mark.django_db
@pytest.mark.parametrize("path,feature_key", ADD_PRODUCT_ENDPOINTS)
def test_trial_admin_can_load_every_add_product_dropdown(
    trial_tenant_admin, path, feature_key
):
    user, domain = trial_tenant_admin
    client = APIClient()
    client.force_authenticate(user=user)

    response = client.get(path, HTTP_HOST=domain.domain)

    assert response.status_code == 200, (
        f"{path} returned {response.status_code}; it is gated on '{feature_key}', "
        "which the trial package must include or this dropdown renders empty."
    )


@pytest.mark.django_db
def test_trial_admin_sees_all_dropdown_features_in_access_me(trial_tenant_admin):
    """The client gates its UI on this payload, so it must agree with the endpoints."""
    user, domain = trial_tenant_admin
    client = APIClient()
    client.force_authenticate(user=user)

    response = client.get("/api/v1/access/me/", HTTP_HOST=domain.domain)

    assert response.status_code == 200
    enabled = set(response.json()["data"]["enabled_features"])
    required = {key for _, key in ADD_PRODUCT_ENDPOINTS}
    assert required <= enabled, (
        f"access/me omits features the add-product endpoints need: "
        f"{sorted(required - enabled)}"
    )
