import pytest
from django.core.management import call_command
from django_tenants.utils import get_public_schema_name, schema_context

from apps.billing.models import Package, TenantProductSubscription
from apps.billing.services.package_assignment import assign_package_to_tenant
from apps.tenancy.models import Tenant


@pytest.mark.django_db
def test_assign_package_syncs_plan_and_features(tenant, public_schema):
    call_command("sync_features")
    call_command("seed_pos_catalog")
    with schema_context(get_public_schema_name()):
        essential = Package.objects.get(slug="essential")
        assign_package_to_tenant(tenant, essential)
        tenant.refresh_from_db()
        assert tenant.plan == "essential"
        assert "storefront" in tenant.features
        assert TenantProductSubscription.objects.filter(
            tenant=tenant, package=essential
        ).exists()

        advance = Package.objects.get(slug="advance")
        assign_package_to_tenant(tenant, advance)
        tenant.refresh_from_db()
        assert tenant.plan == "advance"
        live = TenantProductSubscription.objects.filter(
            tenant=tenant, status__in=["trial", "active"]
        )
        assert live.count() == 1
        assert live.first().package_id == advance.id
