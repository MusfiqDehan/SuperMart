"""API tests for tenant landing settings."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework.test import APIClient

from apps.access.models import Role, RolePermission, UserRole
from shared.cache.helpers import invalidate_tenant_features


def _enable_landing_features(tenant):
    features = dict(tenant.features or {})
    features["website_settings"] = True
    tenant.features = features
    tenant.save(update_fields=["features", "updated_at"])
    invalidate_tenant_features(tenant.id)


def _image(name: str = "hero.png") -> SimpleUploadedFile:
    # A real 1x1 PNG: uploads are re-decoded with Pillow server-side, so fake
    # byte payloads that merely claim to be images are rejected.
    from io import BytesIO

    from PIL import Image

    buffer = BytesIO()
    Image.new("RGB", (1, 1), color=(8, 155, 124)).save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def _grant_website_settings(user, tenant, level="edit"):
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        role, _ = Role.objects.get_or_create(
            slug="website_editor",
            defaults={"name": "Website Editor", "is_system": False},
        )
        RolePermission.objects.get_or_create(
            role=role,
            feature_key="website_settings",
            defaults={"permission_level": level},
        )
        UserRole.objects.get_or_create(
            user_id=user.id,
            user_email=user.email,
            role=role,
        )


@pytest.mark.django_db
def test_landing_settings_get_when_enabled(tenant, tenant_domain, tenant_user):
    tenant.landing_page_enabled = True
    _enable_landing_features(tenant)
    tenant.save(update_fields=["landing_page_enabled"])
    _grant_website_settings(tenant_user, tenant)

    client = APIClient()
    client.force_authenticate(user=tenant_user)
    response = client.get(
        "/api/v1/tenancy/settings/landing/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert response.data["data"]["landing_page_enabled"] is True
    assert response.data["data"]["landing_page"]["primary_cta"]["url"] == "/signin"


@pytest.mark.django_db
def test_landing_settings_patch_when_enabled(tenant, tenant_domain, tenant_user):
    tenant.landing_page_enabled = True
    _enable_landing_features(tenant)
    tenant.save(update_fields=["landing_page_enabled"])
    _grant_website_settings(tenant_user, tenant)

    client = APIClient()
    client.force_authenticate(user=tenant_user)
    response = client.patch(
        "/api/v1/tenancy/settings/landing/",
        {
            "headline": "Hello World",
            "description": "We sell things",
            "primary_cta": {"label": "Login", "url": "/signin"},
            "feature_highlights": [{"title": "Fast", "description": "Quick checkout"}],
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert response.data["data"]["landing_page"]["headline"] == "Hello World"
    with schema_context(get_public_schema_name()):
        tenant.refresh_from_db()
    assert tenant.metadata["landing_page"]["headline"] == "Hello World"


@pytest.mark.django_db
def test_landing_settings_patch_rejected_when_disabled(
    tenant, tenant_domain, tenant_user
):
    tenant.landing_page_enabled = False
    tenant.save(update_fields=["landing_page_enabled"])
    _grant_website_settings(tenant_user, tenant)

    client = APIClient()
    client.force_authenticate(user=tenant_user)
    response = client.patch(
        "/api/v1/tenancy/settings/landing/",
        {"headline": "Nope"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_landing_hero_upload(tenant, tenant_domain, tenant_user, public_schema):
    tenant.landing_page_enabled = True
    _enable_landing_features(tenant)
    tenant.save(update_fields=["landing_page_enabled"])
    _grant_website_settings(tenant_user, tenant)

    client = APIClient()
    client.force_authenticate(user=tenant_user)
    response = client.patch(
        "/api/v1/tenancy/settings/landing/hero/",
        {"file": _image()},
        format="multipart",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert response.data["data"]["hero_image"]["original_filename"] == "hero.png"

    public = APIClient()
    public_response = public.get(
        "/api/v1/tenancy/public/landing/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert public_response.status_code == 200
    assert public_response.data["data"]["hero_image"]["original_filename"] == "hero.png"


@pytest.mark.django_db
def test_landing_settings_requires_permission(tenant, tenant_domain, tenant_user):
    tenant.landing_page_enabled = True
    tenant.save(update_fields=["landing_page_enabled"])

    client = APIClient()
    client.force_authenticate(user=tenant_user)
    response = client.get(
        "/api/v1/tenancy/settings/landing/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403
