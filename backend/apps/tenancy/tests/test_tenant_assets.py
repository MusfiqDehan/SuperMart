"""Tests for tenant profile pictures and company logos."""

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django_tenants.utils import schema_context
from rest_framework.test import APIClient

from apps.access.models import Role, UserRole
from apps.tenancy.serializers import TenantBrandingSerializer, UserProfileSerializer
from apps.tenancy.serializers.tenant_user import TenantUserListSerializer
from shared.services.asset_attachment import (
    AssetAttachmentService,
    TENANT_COMPANY_LOGO_FIELD,
    TENANT_COMPANY_LOGO_ROLE,
    USER_PROFILE_PICTURE_FIELD,
    USER_PROFILE_PICTURE_ROLE,
)


def _image(name: str = "avatar.png") -> SimpleUploadedFile:
    # A real 1x1 PNG: uploads are re-decoded with Pillow server-side, so fake
    # byte payloads that merely claim to be images are rejected.
    from io import BytesIO

    from PIL import Image

    buffer = BytesIO()
    Image.new("RGB", (1, 1), color=(8, 155, 124)).save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def _pdf(name: str = "doc.pdf") -> SimpleUploadedFile:
    return SimpleUploadedFile(name, b"pdf-bytes", content_type="application/pdf")


@pytest.mark.django_db
def test_user_profile_serializer_includes_profile_picture(tenant_schema, tenant_user):
    AssetAttachmentService.attach_image(
        file=_image(),
        parent=tenant_user,
        role=USER_PROFILE_PICTURE_ROLE,
        field_name=USER_PROFILE_PICTURE_FIELD,
    )
    payload = UserProfileSerializer(tenant_user).data
    assert payload["profile_picture"]["mime_type"] == "image/png"
    assert payload["profile_picture"]["original_filename"] == "avatar.png"


@pytest.mark.django_db
def test_user_profile_serializer_null_profile_picture(tenant_schema, tenant_user):
    payload = UserProfileSerializer(tenant_user).data
    assert payload.get("profile_picture") is None


@pytest.mark.django_db
def test_tenant_user_list_serializer_includes_profile_picture(
    tenant_schema, tenant_user
):
    AssetAttachmentService.attach_image(
        file=_image(),
        parent=tenant_user,
        role=USER_PROFILE_PICTURE_ROLE,
        field_name=USER_PROFILE_PICTURE_FIELD,
    )
    asset_map = {tenant_user.id: tenant_user.get_profile_picture_asset()}
    payload = TenantUserListSerializer(
        tenant_user,
        context={"profile_picture_assets": asset_map},
    ).data
    assert payload["profile_picture"]["original_filename"] == "avatar.png"


@pytest.mark.django_db
def test_tenant_branding_serializer_includes_company_logo(tenant, public_schema):
    AssetAttachmentService.attach_image(
        file=_image("logo.png"),
        parent=tenant,
        role=TENANT_COMPANY_LOGO_ROLE,
        field_name=TENANT_COMPANY_LOGO_FIELD,
    )
    payload = TenantBrandingSerializer(tenant).data
    assert payload["company_logo"]["original_filename"] == "logo.png"
    assert payload["primary_color"] == "#7C3AED"
    assert payload["secondary_color"] == "#1E1B4B"


@pytest.mark.django_db
def test_profile_picture_upload_and_delete(
    tenant, tenant_domain, tenant_schema, tenant_user
):
    client = APIClient()
    client.force_authenticate(user=tenant_user)
    upload = client.put(
        "/api/v1/tenancy/me/profile-picture/",
        {"file": _image()},
        format="multipart",
        HTTP_HOST="test-tenant.localhost",
    )
    assert upload.status_code == 200
    assert upload.data["data"]["profile_picture"]["mime_type"] == "image/png"

    me = client.get("/api/v1/tenancy/me/", HTTP_HOST="test-tenant.localhost")
    assert me.data["data"]["profile_picture"]["mime_type"] == "image/png"

    delete = client.delete(
        "/api/v1/tenancy/me/profile-picture/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert delete.status_code == 200
    me_after_delete = client.get(
        "/api/v1/tenancy/me/", HTTP_HOST="test-tenant.localhost"
    )
    assert me_after_delete.data["data"].get("profile_picture") is None


@pytest.mark.django_db
def test_profile_picture_upload_rejects_non_image(
    tenant, tenant_domain, tenant_schema, tenant_user
):
    client = APIClient()
    client.force_authenticate(user=tenant_user)
    response = client.put(
        "/api/v1/tenancy/me/profile-picture/",
        {"file": _pdf()},
        format="multipart",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 400


@pytest.mark.django_db
def test_profile_picture_upload_requires_authentication(tenant, tenant_domain):
    client = APIClient()
    response = client.put(
        "/api/v1/tenancy/me/profile-picture/",
        {"file": _image()},
        format="multipart",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 401


@pytest.mark.django_db
def test_tenant_branding_logo_endpoints(tenant, tenant_domain, tenant_schema):
    from django_tenants.utils import get_public_schema_name
    from apps.tenancy.services.features import invalidate_tenant_features

    with schema_context(get_public_schema_name()):
        tenant.features = {"custom_logo": True, "custom_theme_color": True, "custom_store_name": True}
        tenant.save(update_fields=["features"])
        invalidate_tenant_features(tenant.id)

    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        admin = User.objects.create_user(email="admin@test.com", password="TestPass1!")
        admin_role = Role.objects.create(name="Admin", slug="admin", is_system=True)
        UserRole.objects.create(
            user_id=admin.id,
            user_email=admin.email,
            role=admin_role,
        )

    client = APIClient()
    client.force_authenticate(user=admin)

    upload = client.put(
        "/api/v1/tenancy/settings/branding/logo/",
        {"file": _image("logo.png")},
        format="multipart",
        HTTP_HOST="test-tenant.localhost",
    )
    assert upload.status_code == 200
    assert upload.data["data"]["company_logo"]["original_filename"] == "logo.png"

    branding = client.get(
        "/api/v1/tenancy/settings/branding/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert branding.status_code == 200
    assert branding.data["data"]["company_logo"]["original_filename"] == "logo.png"

    delete = client.delete(
        "/api/v1/tenancy/settings/branding/logo/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert delete.status_code == 200
    branding_after_delete = client.get(
        "/api/v1/tenancy/settings/branding/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert branding_after_delete.data["data"].get("company_logo") is None

    # Disabling custom_logo via Platform Admin override blocks logo upload even for tenant admin
    with schema_context(get_public_schema_name()):
        tenant.features = {"custom_logo": False}
        tenant.save(update_fields=["features"])
        invalidate_tenant_features(tenant.id)

    blocked = client.put(
        "/api/v1/tenancy/settings/branding/logo/",
        {"file": _image("logo.png")},
        format="multipart",
        HTTP_HOST="test-tenant.localhost",
    )
    assert blocked.status_code == 403


@pytest.mark.django_db
def test_tenant_branding_logo_requires_permission(tenant, tenant_domain, tenant_schema):
    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        cashier = User.objects.create_user(
            email="cashier@test.com", password="TestPass1!"
        )
        cashier_role = Role.objects.create(
            name="Cashier", slug="cashier", is_system=True
        )
        UserRole.objects.create(
            user_id=cashier.id,
            user_email=cashier.email,
            role=cashier_role,
        )

    client = APIClient()
    client.force_authenticate(user=cashier)
    response = client.put(
        "/api/v1/tenancy/settings/branding/logo/",
        {"file": _image("logo.png")},
        format="multipart",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_tenant_branding_colors_get_and_patch(tenant, tenant_domain, tenant_schema):
    from django_tenants.utils import get_public_schema_name
    from apps.tenancy.models import PlatformSettings
    from apps.tenancy.services.features import invalidate_tenant_features

    with schema_context(get_public_schema_name()):
        ps = PlatformSettings.get_solo()
        ps.primary_color = "#7C3AED"
        ps.secondary_color = "#1E1B4B"
        ps.save()
        tenant.features = {
            "custom_theme_color": True,
            "custom_store_name": True,
            "custom_logo": True,
        }
        tenant.uses_platform_branding = True
        tenant.save(update_fields=["features", "uses_platform_branding"])
        invalidate_tenant_features(tenant.id)

    User = get_user_model()
    with schema_context(tenant.schema_name):
        connection.set_tenant(tenant)
        admin = User.objects.create_user(
            email="color-admin@test.com", password="TestPass1!"
        )
        admin_role = Role.objects.create(name="Admin", slug="admin", is_system=True)
        UserRole.objects.create(
            user_id=admin.id,
            user_email=admin.email,
            role=admin_role,
        )
        cashier = User.objects.create_user(
            email="color-cashier@test.com", password="TestPass1!"
        )
        cashier_role = Role.objects.create(
            name="Cashier", slug="cashier", is_system=True
        )
        UserRole.objects.create(
            user_id=cashier.id,
            user_email=cashier.email,
            role=cashier_role,
        )

    client = APIClient()
    client.force_authenticate(user=cashier)
    read_as_cashier = client.get(
        "/api/v1/tenancy/settings/branding/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert read_as_cashier.status_code == 200
    assert read_as_cashier.data["data"]["primary_color"] == "#7C3AED"
    assert read_as_cashier.data["data"]["uses_platform_branding"] is True

    # Live inheritance: updating PlatformSettings.primary_color updates inheriting tenants immediately
    with schema_context(get_public_schema_name()):
        ps = PlatformSettings.get_solo()
        ps.primary_color = "#4F46E5"
        ps.save()
    inherited_read = client.get(
        "/api/v1/tenancy/settings/branding/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert inherited_read.status_code == 200
    assert inherited_read.data["data"]["primary_color"] == "#4F46E5"

    cashier_patch = client.patch(
        "/api/v1/tenancy/settings/branding/",
        {"primary_color": "#112233"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert cashier_patch.status_code == 403

    client.force_authenticate(user=admin)
    update = client.patch(
        "/api/v1/tenancy/settings/branding/",
        {"name": "Fresh Violet Mart", "primary_color": "#ff8800", "secondary_color": "#1a1a2e"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert update.status_code == 200
    assert update.data["data"]["name"] == "Fresh Violet Mart"
    assert update.data["data"]["primary_color"] == "#FF8800"
    assert update.data["data"]["secondary_color"] == "#1A1A2E"
    assert update.data["data"]["uses_platform_branding"] is False

    # Reset back to platform default color
    reset = client.patch(
        "/api/v1/tenancy/settings/branding/",
        {"reset_colors": True},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert reset.status_code == 200
    assert reset.data["data"]["uses_platform_branding"] is True
    assert reset.data["data"]["primary_color"] == "#4F46E5"

    # Granular gate: disabling custom_theme_color blocks color changes while allowing store name changes
    with schema_context(get_public_schema_name()):
        tenant.features = {"custom_theme_color": False, "custom_store_name": True}
        tenant.save(update_fields=["features"])
        invalidate_tenant_features(tenant.id)

    color_blocked = client.patch(
        "/api/v1/tenancy/settings/branding/",
        {"primary_color": "#112233"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert color_blocked.status_code == 403

    name_allowed = client.patch(
        "/api/v1/tenancy/settings/branding/",
        {"name": "Renamed Store"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert name_allowed.status_code == 200
    assert name_allowed.data["data"]["name"] == "Renamed Store"

    with schema_context(get_public_schema_name()):
        tenant.features = {"custom_theme_color": True}
        tenant.save(update_fields=["features"])
        invalidate_tenant_features(tenant.id)

    invalid = client.patch(
        "/api/v1/tenancy/settings/branding/",
        {"primary_color": "teal"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert invalid.status_code == 400


@pytest.mark.django_db
def test_public_branding_and_subdomain_check(tenant, tenant_domain, public_schema):
    client = APIClient()
    br = client.get("/api/v1/tenancy/public/branding/", HTTP_HOST="localhost")
    assert br.status_code == 200
    assert br.data["data"]["primary_color"].startswith("#")

    taken = client.get(
        "/api/v1/tenancy/public/check-subdomain/?subdomain=test-tenant",
        HTTP_HOST="localhost",
    )
    assert taken.status_code == 200
    assert taken.data["data"]["valid"] is True
    assert taken.data["data"]["available"] is False

    avail = client.get(
        "/api/v1/tenancy/public/check-subdomain/?subdomain=brand-new-market",
        HTTP_HOST="localhost",
    )
    assert avail.status_code == 200
    assert avail.data["data"]["valid"] is True
    assert avail.data["data"]["available"] is True


@pytest.mark.django_db
def test_login_includes_company_logo_when_configured(
    tenant, tenant_domain, tenant_user, public_schema
):
    AssetAttachmentService.attach_image(
        file=_image("logo.png"),
        parent=tenant,
        role=TENANT_COMPANY_LOGO_ROLE,
        field_name=TENANT_COMPANY_LOGO_FIELD,
    )
    client = APIClient()
    response = client.post(
        "/api/v1/tenancy/auth/login/",
        {
            "email": "user@test.com",
            "password": "TestPass1!",
            "domain": "test-tenant.localhost",
        },
        format="json",
        HTTP_HOST="localhost",
    )
    assert response.status_code == 200
    assert (
        response.data["data"]["tenant"]["company_logo"]["original_filename"]
        == "logo.png"
    )
