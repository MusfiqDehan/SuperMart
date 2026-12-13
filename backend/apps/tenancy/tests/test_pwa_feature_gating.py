"""Tests for the pwa_installable feature flag, package tiers, and public resolve."""

from __future__ import annotations

import pytest
from django.core.management import call_command
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework.test import APIClient

from apps.billing.models import Package
from apps.tenancy.feature_registry import default_feature_keys
from apps.tenancy.models import Feature
from shared.cache.helpers import invalidate_tenant_features


@pytest.mark.django_db
def test_pwa_installable_in_registry_and_seeded_tiers(public_schema):
    assert "pwa_installable" in default_feature_keys()

    with schema_context(get_public_schema_name()):
        call_command("sync_features")
        call_command("seed_pos_catalog")

        essential = Package.objects.get(slug="essential")
        advance = Package.objects.get(slug="advance")
        enterprise = Package.objects.get(slug="enterprise")

        essential_keys = {
            pf.feature.key for pf in essential.package_features.select_related("feature")
        }
        advance_keys = {
            pf.feature.key for pf in advance.package_features.select_related("feature")
        }
        enterprise_keys = {
            pf.feature.key for pf in enterprise.package_features.select_related("feature")
        }

    assert "pwa_installable" not in essential_keys
    assert "pwa_installable" in advance_keys
    assert "pwa_installable" in enterprise_keys


@pytest.mark.django_db
def test_public_resolve_reflects_pwa_installable_overrides_and_global_flag(
    tenant, tenant_domain
):
    client = APIClient()

    with schema_context(get_public_schema_name()):
        call_command("sync_features")
        tenant.features = {**(tenant.features or {}), "pwa_installable": True}
        tenant.save(update_fields=["features", "updated_at"])
        invalidate_tenant_features(tenant.id)

    res = client.get(
        "/api/v1/tenancy/public/resolve/",
        HTTP_HOST=tenant_domain.domain,
    )
    assert res.status_code == 200
    assert res.json()["data"]["pwa_installable"] is True

    # Per-tenant disable override
    with schema_context(get_public_schema_name()):
        tenant.features = {**(tenant.features or {}), "pwa_installable": False}
        tenant.save(update_fields=["features", "updated_at"])
        invalidate_tenant_features(tenant.id)

    res_disabled = client.get(
        "/api/v1/tenancy/public/resolve/",
        HTTP_HOST=tenant_domain.domain,
    )
    assert res_disabled.status_code == 200
    assert res_disabled.json()["data"]["pwa_installable"] is False

    # Global Feature kill-switch overrides tenant True
    with schema_context(get_public_schema_name()):
        tenant.features = {**(tenant.features or {}), "pwa_installable": True}
        tenant.save(update_fields=["features", "updated_at"])
        Feature.objects.filter(key="pwa_installable").update(is_enabled=False)
        invalidate_tenant_features(tenant.id)

    res_global_off = client.get(
        "/api/v1/tenancy/public/resolve/",
        HTTP_HOST=tenant_domain.domain,
    )
    assert res_global_off.status_code == 200
    assert res_global_off.json()["data"]["pwa_installable"] is False
