"""API tests for unauthenticated public QR/barcode scan lookup."""

import pytest
from rest_framework.test import APIClient

from apps.inventory.models import ScanProfile


@pytest.fixture
def scan_catalog(tenant_schema):
    from apps.inventory.models import Category, Product, ProductPackage, Unit

    category = Category.objects.create(name="Grocery", slug="grocery-scan")
    unit = Unit.objects.create(name="Piece", short_name="pc")
    product = Product.objects.create(
        name="Soap Bar",
        slug="soap-bar-scan",
        sku="SB-SCAN-001",
        barcode="PROD-SCAN-001",
        category=category,
        unit=unit,
        price="2.50",
        selling_type="wholesale",
        manufactured_at="2026-03-01",
        expires_at="2027-03-01",
    )
    package = ProductPackage.objects.create(
        name="Soap Case",
        sku="PKG-SCAN-001",
        barcode="PKG-SCAN-001",
        product=product,
        unit_quantity=20,
    )
    return {"product": product, "package": package}


@pytest.mark.django_db
def test_public_scan_product_without_auth(tenant_domain, scan_catalog):
    client = APIClient()
    response = client.get(
        "/api/v1/inventory/public/scan/PROD-SCAN-001/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    data = response.data["data"]
    assert data["entity_type"] == "product"
    assert data["details"]["product_name"] == "Soap Bar"
    assert data["details"]["sku"] == "SB-SCAN-001"
    assert data["details"]["barcode"] == "PROD-SCAN-001"
    assert data["details"]["price"] == "2.50"
    assert data["details"]["manufactured_at"] == "2026-03-01"
    assert data["details"]["expires_at"] == "2027-03-01"
    assert "product_id" not in data
    assert "available_stock" not in data


@pytest.mark.django_db
def test_public_scan_package_without_auth(tenant_domain, scan_catalog):
    client = APIClient()
    response = client.get(
        "/api/v1/inventory/public/scan/PKG-SCAN-001/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    data = response.data["data"]
    assert data["entity_type"] == "package"
    assert data["details"]["package_name"] == "Soap Case"
    assert data["details"]["unit_quantity"] == 20


@pytest.mark.django_db
def test_public_scan_unknown_code_returns_404(tenant_domain, scan_catalog):
    client = APIClient()
    response = client.get(
        "/api/v1/inventory/public/scan/UNKNOWN-CODE/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 404


@pytest.mark.django_db
def test_public_scan_respects_scan_profile_fields(tenant_domain, scan_catalog):
    ScanProfile.objects.create(
        name="Limited Public",
        print_fields={"product_name": True},
        scan_fields={"product_name": True, "barcode": True},
        qr_payload_mode=ScanProfile.QR_MODE_URL,
    )
    client = APIClient()
    response = client.get(
        "/api/v1/inventory/public/scan/PROD-SCAN-001/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    details = response.data["data"]["details"]
    assert "product_name" in details
    assert "barcode" in details
    assert "price" not in details
    assert "sku" not in details
