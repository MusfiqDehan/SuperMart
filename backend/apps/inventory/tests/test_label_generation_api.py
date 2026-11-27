"""API tests for label generation endpoints."""

import base64
import io

import pytest
from PIL import Image
from rest_framework.test import APIClient

from apps.access.models import Role, RolePermission, UserRole
from apps.inventory.models import LabelPreset


@pytest.fixture
def label_catalog(tenant_schema, package_setup):
    return package_setup


@pytest.fixture
def barcode_preset(tenant_schema):
    preset = LabelPreset.objects.filter(
        code_type=LabelPreset.CODE_BARCODE, name="A4 Barcode"
    ).first()
    assert preset is not None
    return preset


@pytest.fixture
def qrcode_preset(tenant_schema):
    preset = LabelPreset.objects.filter(
        code_type=LabelPreset.CODE_QRCODE, name="A4 QR Code"
    ).first()
    assert preset is not None
    return preset


@pytest.fixture
def barcodes_only_user(tenant_schema, inventory_features):
    from django.contrib.auth import get_user_model

    User = get_user_model()
    role = Role.objects.create(name="Barcode Only", slug="barcode_only", is_system=True)
    RolePermission.objects.create(
        role=role, feature_key="barcodes", permission_level="edit"
    )
    user = User.objects.create_user(
        email="barcode@inventory.test",
        password="TestPass1!",
    )
    UserRole.objects.create(user_id=user.id, user_email=user.email, role=role)
    return user


def _batch_payload(preset, product, branch, warehouse=None, **extra):
    payload = {
        "preset_id": str(preset.id),
        "branch_id": str(branch.id),
        "items": [
            {
                "entity_type": "product",
                "entity_id": str(product.id),
                "quantity": 1,
            }
        ],
        **extra,
    }
    if warehouse is not None:
        payload["warehouse_id"] = str(warehouse.id)
    return payload


@pytest.mark.django_db
def test_label_batch_single_product(
    tenant_domain, tenant_admin, label_catalog, barcode_preset
):
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    branch = label_catalog["branch"]
    product = label_catalog["product"]
    response = client.post(
        "/api/v1/inventory/labels/batch/",
        _batch_payload(barcode_preset, product, branch),
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    labels = response.data["data"]
    assert len(labels) == 1
    assert labels[0]["entity_type"] == "product"
    assert labels[0]["image_base64"]


@pytest.mark.django_db
def test_label_batch_package_and_units(
    tenant_domain, tenant_admin, label_catalog, barcode_preset
):
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    branch = label_catalog["branch"]
    product = label_catalog["product"]
    package = label_catalog["package"]
    response = client.post(
        "/api/v1/inventory/labels/batch/",
        {
            "preset_id": str(barcode_preset.id),
            "branch_id": str(branch.id),
            "items": [
                {
                    "entity_type": "package",
                    "entity_id": str(package.id),
                    "quantity": 1,
                },
                {
                    "entity_type": "product",
                    "entity_id": str(product.id),
                    "quantity": 2,
                },
            ],
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert len(response.data["data"]) == 3


@pytest.mark.django_db
def test_label_batch_custom_size(tenant_domain, tenant_admin, label_catalog):
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    branch = label_catalog["branch"]
    product = label_catalog["product"]
    response = client.post(
        "/api/v1/inventory/labels/batch/",
        {
            "code_type": "barcode",
            "label_size": {"width_mm": "50.00", "height_mm": "30.00"},
            "branch_id": str(branch.id),
            "items": [
                {
                    "entity_type": "product",
                    "entity_id": str(product.id),
                    "quantity": 1,
                }
            ],
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    image_bytes = base64.b64decode(response.data["data"][0]["image_base64"])
    img = Image.open(io.BytesIO(image_bytes))
    assert img.width == max(int(50 * 3.78), 120)
    assert img.height == max(int(30 * 3.78), 80)


@pytest.mark.django_db
def test_label_batch_rejects_both_preset_and_size(
    tenant_domain, tenant_admin, label_catalog, barcode_preset
):
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    branch = label_catalog["branch"]
    product = label_catalog["product"]
    response = client.post(
        "/api/v1/inventory/labels/batch/",
        {
            "preset_id": str(barcode_preset.id),
            "code_type": "barcode",
            "label_size": {"width_mm": "50.00", "height_mm": "30.00"},
            "branch_id": str(branch.id),
            "items": [
                {
                    "entity_type": "product",
                    "entity_id": str(product.id),
                    "quantity": 1,
                }
            ],
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 400


@pytest.mark.django_db
def test_label_batch_warehouse_name_in_print_fields(
    tenant_domain, tenant_admin, label_catalog, barcode_preset
):
    from apps.inventory.models.location import Warehouse

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    branch = label_catalog["branch"]
    product = label_catalog["product"]
    warehouse = Warehouse.objects.create(name="Main WH", code="WH-MAIN")
    response = client.post(
        "/api/v1/inventory/labels/batch/",
        _batch_payload(
            barcode_preset,
            product,
            branch,
            warehouse=warehouse,
            print_fields={"warehouse_name": True, "store_name": False},
        ),
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    print_fields = response.data["data"][0]["print_fields"]
    assert print_fields.get("warehouse_name") == "Main WH"
    assert "store_name" not in print_fields


@pytest.mark.django_db
def test_label_batch_qrcode_permission_denied(
    tenant_domain, barcodes_only_user, label_catalog, qrcode_preset
):
    client = APIClient()
    client.force_authenticate(user=barcodes_only_user)
    branch = label_catalog["branch"]
    product = label_catalog["product"]
    response = client.post(
        "/api/v1/inventory/labels/batch/",
        _batch_payload(qrcode_preset, product, branch),
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_package_list_filter_by_product(tenant_domain, tenant_admin, label_catalog):
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    product = label_catalog["product"]
    response = client.get(
        f"/api/v1/inventory/packages/?product={product.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    items = response.data["data"]["items"]
    assert len(items) == 1
    assert str(items[0]["product"]) == str(product.id)


@pytest.mark.django_db
def test_label_preview_barcode(
    tenant_domain, tenant_admin, label_catalog, barcode_preset
):
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    branch = label_catalog["branch"]
    product = label_catalog["product"]
    response = client.post(
        "/api/v1/inventory/labels/preview/",
        {
            "preset_id": str(barcode_preset.id),
            "branch_id": str(branch.id),
            "entity_type": "product",
            "entity_id": str(product.id),
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert response.data["data"]["image_base64"]
