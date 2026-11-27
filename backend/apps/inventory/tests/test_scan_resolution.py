"""Tests for barcode scan resolution and label batch services."""

from decimal import Decimal

import pytest

from apps.inventory.models import (
    LabelPreset,
    Product,
    ProductPackage,
    ProductVariant,
    ScanProfile,
)
from apps.inventory.services.barcode import (
    BarcodeAssignmentService,
    BarcodeImageService,
    LabelBatchService,
    QRCodeImageService,
    ScanResolutionService,
)
from apps.inventory.services.stock import StockService
from shared.responses.exceptions import DomainAPIException


@pytest.fixture
def catalog(tenant_schema):
    from apps.inventory.models import Category, Unit

    category = Category.objects.create(name="Soap", slug="soap")
    unit = Unit.objects.create(name="Piece", short_name="pc")
    product = Product.objects.create(
        name="Hand Soap",
        slug="hand-soap",
        sku="SOAP-001",
        barcode="111222333",
        category=category,
        unit=unit,
        price="5.00",
        selling_type=Product.SELLING_WHOLESALE,
    )
    variant = ProductVariant.objects.create(
        product=product,
        sku="SOAP-V1",
        barcode="444555666",
        price="6.00",
    )
    package = ProductPackage.objects.create(
        name="Soap Case",
        sku="CASE-001",
        barcode="777888999",
        product=product,
        unit_quantity=20,
        package_type=ProductPackage.TYPE_CASE,
    )
    return {"product": product, "variant": variant, "package": package}


@pytest.mark.django_db
def test_scan_resolves_package_first(catalog):
    match = ScanResolutionService.resolve("777888999")
    assert match.entity_type == "package"
    assert match.package.id == catalog["package"].id


@pytest.mark.django_db
def test_scan_resolves_variant(catalog):
    match = ScanResolutionService.resolve("444555666")
    assert match.entity_type == "variant"
    assert match.variant.id == catalog["variant"].id


@pytest.mark.django_db
def test_scan_resolves_product(catalog):
    match = ScanResolutionService.resolve("111222333")
    assert match.entity_type == "product"
    assert match.product.id == catalog["product"].id


@pytest.mark.django_db
def test_scan_unknown_raises(catalog):
    with pytest.raises(DomainAPIException) as exc:
        ScanResolutionService.resolve("UNKNOWN-CODE")
    assert exc.value.status_code == 404


@pytest.mark.django_db
def test_scan_payload_includes_product_dates(catalog):
    from datetime import date

    from apps.inventory.views.packaging import _build_scan_payload

    product = catalog["product"]
    product.manufactured_at = date(2026, 1, 1)
    product.expires_at = date(2027, 1, 1)
    product.save(update_fields=["manufactured_at", "expires_at", "updated_at"])
    match = ScanResolutionService.resolve("111222333")
    payload = _build_scan_payload(match, None)
    assert payload["manufactured_at"] == "2026-01-01"
    assert payload["expires_at"] == "2027-01-01"


@pytest.mark.django_db
def test_barcode_uniqueness_validation(catalog):
    with pytest.raises(DomainAPIException):
        BarcodeAssignmentService.validate_unique(
            catalog["product"].barcode,
            exclude={"variant": catalog["variant"].id},
        )


@pytest.mark.django_db
def test_barcode_render_falls_back_for_alphanumeric_ean13():
    png = BarcodeImageService.render_png(
        code="PRO8783405112",
        symbology="ean13",
    )
    assert png.startswith(b"\x89PNG")


@pytest.mark.django_db
def test_barcode_render_falls_back_for_invalid_ean13_length():
    png = BarcodeImageService.render_png(
        code="1234567890",
        symbology="ean13",
    )
    assert png.startswith(b"\x89PNG")


@pytest.mark.django_db
def test_label_batch_alphanumeric_barcode_with_ean13_preset(
    catalog, branch_manager_user
):
    _, branch = branch_manager_user
    product = catalog["product"]
    product.barcode = "PRO8783405112"
    product.save(update_fields=["barcode", "updated_at"])
    preset = LabelPreset.objects.create(
        name="EAN A6",
        code_type=LabelPreset.CODE_BARCODE,
        width_mm=105,
        height_mm=148,
        symbology=LabelPreset.SYMB_EAN13,
    )
    profile = ScanProfile.objects.create(
        name="Default",
        print_fields={"product_name": True, "barcode": True},
        scan_fields={"product_name": True, "barcode": True},
    )
    labels = LabelBatchService.generate_batch(
        items=[
            {
                "entity_type": "product",
                "entity_id": product.id,
                "quantity": 20,
            },
        ],
        preset=preset,
        profile=profile,
        branch=branch,
    )
    assert len(labels) == 20
    assert labels[0]["image_base64"]


@pytest.mark.django_db
def test_label_batch_expands_quantities(catalog, branch_manager_user):
    _, branch = branch_manager_user
    preset = LabelPreset.objects.create(
        name="Test A6",
        code_type=LabelPreset.CODE_BARCODE,
        width_mm=105,
        height_mm=148,
        symbology=LabelPreset.SYMB_CODE128,
    )
    profile = ScanProfile.objects.create(
        name="Default",
        print_fields={"product_name": True, "barcode": True},
        scan_fields={"product_name": True, "barcode": True},
    )
    labels = LabelBatchService.generate_batch(
        items=[
            {
                "entity_type": "package",
                "entity_id": catalog["package"].id,
                "quantity": 1,
            },
            {
                "entity_type": "product",
                "entity_id": catalog["product"].id,
                "quantity": 2,
            },
        ],
        preset=preset,
        profile=profile,
        branch=branch,
    )
    assert len(labels) == 3
    assert labels[0]["entity_type"] == "package"
    assert labels[0]["image_base64"]


@pytest.mark.django_db
def test_qr_payload_defaults_to_public_scan_url():
    payload = QRCodeImageService.build_payload(
        code="PKG-SCAN-001",
        profile=None,
        tenant_host="demo.supermart.com",
    )
    assert payload == "https://demo.supermart.com/scan/PKG-SCAN-001"


@pytest.mark.django_db
def test_qr_payload_code_mode_when_profile_requests_code():
    profile = ScanProfile(
        qr_payload_mode=ScanProfile.QR_MODE_CODE,
    )
    payload = QRCodeImageService.build_payload(
        code="PKG-SCAN-001",
        profile=profile,
        tenant_host="demo.supermart.com",
    )
    assert payload == "PKG-SCAN-001"


@pytest.mark.django_db
def test_branch_stock_for_package(catalog, branch_manager_user):
    _, branch = branch_manager_user
    package = catalog["package"]
    stock = StockService.get_or_create_branch_package_stock(
        branch=branch, product_package=package
    )
    StockService.increment(
        stock_level_id=stock.id,
        quantity=Decimal("5"),
        movement_type="adjustment",
    )
    match = ScanResolutionService.resolve(package.barcode)
    qty = ScanResolutionService.branch_stock(branch_id=branch.id, match=match)
    assert qty == Decimal("5")
