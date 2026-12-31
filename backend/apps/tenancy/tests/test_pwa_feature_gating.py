"""Tests for the pwa_installable feature flag, separate storefront logo, and app_releases."""

from __future__ import annotations

import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django_tenants.utils import get_public_schema_name, schema_context
from PIL import Image
from rest_framework.test import APIClient

from apps.billing.models import Package
from apps.ecommerce.models import StorefrontSettings
from apps.tenancy.feature_registry import default_feature_keys
from apps.tenancy.models import Feature
from apps.tenancy.services.app_releases import normalize_app_releases
from shared.cache.helpers import invalidate_tenant_features
from shared.services.asset_attachment import (
    AssetAttachmentService,
    TENANT_COMPANY_LOGO_FIELD,
    TENANT_COMPANY_LOGO_ROLE,
)


def _png_upload(name: str, color: tuple[int, int, int]) -> SimpleUploadedFile:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color).save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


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


def test_normalize_app_releases_validates_urls_and_surfaces():
    valid = normalize_app_releases(
        {
            "workspace": {
                "version": "1.2.0",
                "linux_deb": "https://releases.example.com/demo-workspace_1.2.0_amd64.deb",
                "windows": "https://releases.example.com/demo-workspace-1.2.0.msi",
            },
            "storefront": {
                "version": "1.2.0",
                "android_apk": "https://releases.example.com/demo-store.apk",
            },
        }
    )
    assert valid["workspace"]["linux_deb"].endswith(".deb")
    assert valid["storefront"]["android_apk"].endswith(".apk")

    with pytest.raises(ValueError, match="https://"):
        normalize_app_releases({"workspace": {"windows": "javascript:alert(1)"}})

    with pytest.raises(ValueError, match="https://"):
        normalize_app_releases({"workspace": {"linux_deb": "http://insecure.example.com/a.deb"}})

    with pytest.raises(ValueError, match="Unsupported app_releases surface"):
        normalize_app_releases({"unknown": {"windows": "https://example.com/a.msi"}})


@pytest.mark.django_db
def test_separate_storefront_logo_and_gated_app_releases_in_public_resolve(
    tenant, tenant_domain
):
    client = APIClient()

    with schema_context(get_public_schema_name()):
        call_command("sync_features")
        AssetAttachmentService.attach_image(
            file=_png_upload("company.png", (30, 80, 200)),
            parent=tenant,
            role=TENANT_COMPANY_LOGO_ROLE,
            field_name=TENANT_COMPANY_LOGO_FIELD,
        )
        tenant.features = {**(tenant.features or {}), "pwa_installable": True}
        tenant.save(update_fields=["features", "updated_at"])
        invalidate_tenant_features(tenant.id)

        call_command(
            "publish_tenant_app_release",
            slug=tenant.slug,
            surface="workspace",
            app_version="1.0.0",
            linux_deb="https://downloads.example.com/test-workspace.deb",
        )

    with schema_context(tenant.schema_name):
        sf, _ = StorefrontSettings.objects.get_or_create()
        AssetAttachmentService.attach_image(
            file=_png_upload("storefront.png", (20, 180, 90)),
            parent=sf,
            role="logo",
            field_name="storefront_logo",
        )

    res = client.get(
        "/api/v1/tenancy/public/resolve/",
        HTTP_HOST=tenant_domain.domain,
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["company_logo"]["original_filename"] == "company.png"
    assert data["storefront_logo"]["original_filename"] == "storefront.png"
    assert data["company_logo"]["url"] != data["storefront_logo"]["url"]
    assert (
        data["app_releases"]["workspace"]["linux_deb"]
        == "https://downloads.example.com/test-workspace.deb"
    )

    # When pwa_installable is disabled, app_releases is hidden from public resolve
    with schema_context(get_public_schema_name()):
        tenant.features = {**(tenant.features or {}), "pwa_installable": False}
        tenant.save(update_fields=["features", "updated_at"])
        invalidate_tenant_features(tenant.id)

    res_off = client.get(
        "/api/v1/tenancy/public/resolve/",
        HTTP_HOST=tenant_domain.domain,
    )
    assert res_off.status_code == 200
    assert not res_off.json()["data"].get("app_releases")
