"""API tests for barcode generate and render endpoints."""

import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_barcode_generate_returns_code_and_image(tenant_domain, tenant_admin):
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.post(
        "/api/v1/inventory/barcodes/generate/",
        {"symbology": "code128"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    data = response.data["data"]
    assert data["barcode"].startswith("PRD")
    assert data["symbology"] == "code128"
    assert data["image_base64"]


@pytest.mark.django_db
def test_barcode_render_validates_duplicate(tenant_domain, tenant_admin, tenant_schema):
    from apps.inventory.models import Category, Product, Unit

    category = Category.objects.create(name="Gen", slug="gen")
    unit = Unit.objects.create(name="Pc", short_name="pc")
    product = Product.objects.create(
        name="Existing",
        slug="existing",
        sku="EXIST-001",
        barcode="DUPE-001",
        category=category,
        unit=unit,
    )

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.post(
        "/api/v1/inventory/barcodes/render/",
        {"code": "DUPE-001", "symbology": "code128"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 400

    ok = client.post(
        "/api/v1/inventory/barcodes/render/",
        {
            "code": "DUPE-001",
            "symbology": "code128",
            "exclude_product_id": str(product.id),
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert ok.status_code == 200
    assert ok.data["data"]["image_base64"]
