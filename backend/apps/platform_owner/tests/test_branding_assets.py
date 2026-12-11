"""Tests for Platform and Tenant favicon & social media cover upload, public resolution, and feature gating."""

from __future__ import annotations

import io

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django_tenants.utils import get_public_schema_name, schema_context
from PIL import Image
from rest_framework.test import APIClient

from apps.access.models import Role, UserRole
from shared.cache.helpers import invalidate_tenant_features


def _png_bytes(color=(124, 58, 237), size=(64, 64)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()


def _make_upload(name: str, size=(64, 64)) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, _png_bytes(size=size), content_type="image/png")


@pytest.mark.django_db
def test_platform_favicon_and_social_cover_upload_public_exposure_and_delete(public_schema):
    User = get_user_model()
    with schema_context(get_public_schema_name()):
        admin = User.objects.create_superadmin(
            email="branding-assets-admin@example.com",
            password="StrongPassword123!",
        )

    client = APIClient()
    client.force_authenticate(user=admin)

    # 1. Upload platform favicon
    fav_res = client.put(
        "/api/v1/platform-owner/settings/favicon/",
        {"file": _make_upload("platform-fav.png", (64, 64))},
        format="multipart",
        HTTP_HOST="localhost",
    )
    assert fav_res.status_code == 200
    assert fav_res.data["data"]["favicon"]["url"]

    # 2. Upload platform social cover
    og_res = client.put(
        "/api/v1/platform-owner/settings/social-cover/",
        {"file": _make_upload("platform-og.png", (1200, 630))},
        format="multipart",
        HTTP_HOST="localhost",
    )
    assert og_res.status_code == 200
    assert og_res.data["data"]["social_cover"]["url"]

    # 3. Exposed on both PlatformSettings GET and public branding endpoint
    settings_res = client.get("/api/v1/platform-owner/settings/", HTTP_HOST="localhost")
    assert settings_res.status_code == 200
    assert settings_res.data["data"]["favicon"]["url"]
    assert settings_res.data["data"]["social_cover"]["url"]

    anon = APIClient()
    pub_res = anon.get("/api/v1/tenancy/public/branding/", HTTP_HOST="localhost")
    assert pub_res.status_code == 200
    assert pub_res.data["data"]["favicon"]["url"]
    assert pub_res.data["data"]["social_cover"]["url"]

    # 4. Delete both and verify cleared
    del_fav = client.delete("/api/v1/platform-owner/settings/favicon/", HTTP_HOST="localhost")
    assert del_fav.status_code == 200
    del_og = client.delete("/api/v1/platform-owner/settings/social-cover/", HTTP_HOST="localhost")
    assert del_og.status_code == 200

    pub_after = anon.get("/api/v1/tenancy/public/branding/", HTTP_HOST="localhost")
    assert pub_after.status_code == 200
    assert pub_after.data["data"].get("favicon") is None
    assert pub_after.data["data"].get("social_cover") is None


@pytest.mark.django_db
def test_tenant_favicon_and_social_cover_feature_gated_and_exposed(
    tenant, tenant_domain, tenant_schema, public_schema
):
    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        t_admin = User.objects.create_user(
            email="sf-cover-admin@test.com",
            password="TestPassword1!",
            email_verified=True,
        )
        role, _ = Role.objects.get_or_create(
            slug="admin", defaults={"name": "Admin", "is_system": True}
        )
        UserRole.objects.get_or_create(
            user_id=t_admin.id, defaults={"user_email": t_admin.email, "role": role}
        )

    client = APIClient()
    client.force_authenticate(user=t_admin)

    # Enable storefront + custom_logo
    with schema_context(get_public_schema_name()):
        tenant.features = {
            "storefront": {"enabled": True, "force_enable": True},
            "custom_logo": {"enabled": True, "force_enable": True},
        }
        tenant.save(update_fields=["features"])
        invalidate_tenant_features(tenant.id)

    og_res = client.put(
        "/api/v1/ecommerce/admin/storefront/social-cover/",
        {"file": _make_upload("tenant-og.png", (1200, 630))},
        format="multipart",
        HTTP_HOST="test-tenant.localhost",
    )
    assert og_res.status_code == 200
    assert og_res.data["data"]["social_cover"]["url"]

    fav_res = client.put(
        "/api/v1/ecommerce/admin/storefront/favicon/",
        {"file": _make_upload("tenant-fav.png", (64, 64))},
        format="multipart",
        HTTP_HOST="test-tenant.localhost",
    )
    assert fav_res.status_code == 200
    assert fav_res.data["data"]["favicon"]["url"]

    # Verify exposed in public tenant resolve
    anon = APIClient()
    resolve_res = anon.get("/api/v1/tenancy/public/resolve/", HTTP_HOST="test-tenant.localhost")
    assert resolve_res.status_code == 200
    assert resolve_res.data["data"]["favicon"]["url"]
    assert resolve_res.data["data"]["social_cover"]["url"]

    # Disable custom_logo -> both favicon and social cover uploads must return 403
    with schema_context(get_public_schema_name()):
        tenant.features = {
            "storefront": {"enabled": True, "force_enable": True},
            "custom_logo": False,
        }
        tenant.save(update_fields=["features"])
        invalidate_tenant_features(tenant.id)

    blocked_og = client.put(
        "/api/v1/ecommerce/admin/storefront/social-cover/",
        {"file": _make_upload("blocked-og.png", (1200, 630))},
        format="multipart",
        HTTP_HOST="test-tenant.localhost",
    )
    assert blocked_og.status_code == 403

    blocked_fav = client.put(
        "/api/v1/ecommerce/admin/storefront/favicon/",
        {"file": _make_upload("blocked-fav.png", (64, 64))},
        format="multipart",
        HTTP_HOST="test-tenant.localhost",
    )
    assert blocked_fav.status_code == 403
