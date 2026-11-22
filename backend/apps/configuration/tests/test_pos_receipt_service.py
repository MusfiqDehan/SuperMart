"""Unit tests for receipt service."""

from decimal import Decimal

import pytest

from apps.configuration.models import (
    POSCheckoutReceiptBranchConfig,
    POSCheckoutReceiptConfig,
)
from apps.configuration.services.pos_receipt import (
    RECEIPT_FIELD_CATALOG,
    ReceiptService,
)
from apps.configuration.services.receipt_pdf import render_checkout_receipt_pdf
from apps.inventory.models import (
    Category,
    Customer,
    Product,
    SaleDiscount,
    Unit,
    Warranty,
)
from apps.inventory.services.checkout import CheckoutService
from apps.inventory.services.stock import StockService


@pytest.mark.django_db
def test_receipt_field_catalog_has_required_keys():
    keys = {item["key"] for item in RECEIPT_FIELD_CATALOG}
    for required in (
        "store_name",
        "warehouse_name",
        "line_serial",
        "product_name",
        "line_discount",
        "customer_name",
        "cashier_name",
        "ref_number",
        "return_policy",
        "footer",
        "receipt_barcode",
        "receipt_qr_code",
        "product_qr_code",
        "loyalty_points_earned",
    ):
        assert required in keys
    groups = {item["group"] for item in RECEIPT_FIELD_CATALOG}
    for group in (
        "store",
        "branch",
        "warehouse",
        "transaction",
        "staff",
        "customer",
        "products",
        "tax",
        "payments",
        "promotions",
        "loyalty",
        "policy",
        "footer",
        "barcode",
        "qr",
    ):
        assert group in groups
    for item in RECEIPT_FIELD_CATALOG:
        assert item["label"]
        assert item["group"]
        assert isinstance(item["default"], bool)


@pytest.mark.django_db
def test_effective_config_branch_override(tenant_schema, config_branch_manager):
    _, branch = config_branch_manager
    POSCheckoutReceiptConfig.objects.create(
        enabled_fields={"return_policy": True, "customer_email": True},
        return_policy_text="Base policy",
    )
    POSCheckoutReceiptBranchConfig.objects.create(
        branch=branch,
        enabled_fields={"return_policy": False},
        return_policy_text="Branch policy",
    )
    effective = ReceiptService.get_effective_config(branch)
    assert effective["enabled_fields"]["return_policy"] is False
    assert effective["enabled_fields"]["customer_email"] is True
    assert effective["return_policy_text"] == "Branch policy"


@pytest.mark.django_db
def test_build_payload_respects_enabled_fields(tenant_schema, config_branch_manager):
    user, branch = config_branch_manager
    category = Category.objects.create(name="Cat", slug="cat")
    unit = Unit.objects.create(name="Unit", short_name="u")
    product = Product.objects.create(
        name="Widget",
        slug="widget",
        sku="W-1",
        category=category,
        unit=unit,
        price="15.00",
    )
    stock = StockService.get_or_create_branch_stock(branch=branch, product=product)
    StockService.increment(
        stock_level_id=stock.id,
        quantity=Decimal("5"),
        movement_type="adjustment",
    )
    customer = Customer.objects.create(
        name="Jane",
        email="jane@example.com",
        phone="555",
        branch=branch,
    )
    sale = CheckoutService.checkout(
        branch=branch,
        cashier=user,
        customer=customer,
        lines=[{"product": product, "quantity": Decimal("1"), "unit_price": "15.00"}],
        payments=[{"method": "cash", "amount": "15.00"}],
        idempotency_key="receipt-unit-1",
    )
    POSCheckoutReceiptConfig.objects.create(
        enabled_fields={
            **ReceiptService.default_enabled_fields(),
            "customer_email": False,
            "product_qr_code": False,
        }
    )
    payload = ReceiptService.build_payload(sale)
    assert "customer" in payload
    assert "email" not in payload["customer"]
    assert "qr_codes" not in payload
    assert payload["lines"][0]["item"] == "Widget"


@pytest.mark.django_db
def test_build_payload_includes_store_and_receipt_barcode(
    tenant_schema, config_branch_manager, tenant
):
    user, branch = config_branch_manager
    category = Category.objects.create(name="Cat", slug="cat-store")
    unit = Unit.objects.create(name="Unit", short_name="u")
    product = Product.objects.create(
        name="Mug",
        slug="mug",
        sku="MG-1",
        category=category,
        unit=unit,
        price="8.00",
    )
    stock = StockService.get_or_create_branch_stock(branch=branch, product=product)
    StockService.increment(
        stock_level_id=stock.id,
        quantity=Decimal("2"),
        movement_type="adjustment",
    )
    sale = CheckoutService.checkout(
        branch=branch,
        cashier=user,
        lines=[{"product": product, "quantity": Decimal("1"), "unit_price": "8.00"}],
        payments=[{"method": "cash", "amount": "8.00"}],
        idempotency_key="receipt-store-1",
    )
    POSCheckoutReceiptConfig.objects.create(
        enabled_fields={
            **ReceiptService.default_enabled_fields(),
            "store_name": True,
            "receipt_barcode": True,
        }
    )
    payload = ReceiptService.build_payload(sale)
    assert payload["store"]["name"] == tenant.name
    assert payload["barcode"]["value"] == sale.ref_number
    assert payload["barcode"]["image_base64"]


@pytest.mark.django_db
def test_build_payload_includes_warranty_and_discounts(
    tenant_schema, config_branch_manager
):
    user, branch = config_branch_manager
    category = Category.objects.create(name="Cat", slug="cat2")
    unit = Unit.objects.create(name="Unit", short_name="u2")
    warranty = Warranty.objects.create(name="1 Year", duration_days=365)
    product = Product.objects.create(
        name="Phone",
        slug="phone",
        sku="PH-1",
        category=category,
        unit=unit,
        price="100.00",
        warranty=warranty,
    )
    stock = StockService.get_or_create_branch_stock(branch=branch, product=product)
    StockService.increment(
        stock_level_id=stock.id,
        quantity=Decimal("2"),
        movement_type="adjustment",
    )
    sale = CheckoutService.checkout(
        branch=branch,
        cashier=user,
        lines=[{"product": product, "quantity": Decimal("1"), "unit_price": "100.00"}],
        payments=[{"method": "cash", "amount": "100.00"}],
        idempotency_key="receipt-unit-2",
    )
    SaleDiscount.objects.create(
        sale=sale,
        discount_type=SaleDiscount.TYPE_LOYALTY,
        reference_id=sale.id,
        amount=Decimal("5.00"),
    )
    POSCheckoutReceiptConfig.objects.create(
        enabled_fields={
            **ReceiptService.default_enabled_fields(),
            "warranty": True,
            "loyalty_discount": True,
        }
    )
    payload = ReceiptService.build_payload(sale)
    assert payload["lines"][0]["warranty"]["name"] == "1 Year"
    assert payload["discounts"]["loyalty"] == "5"


@pytest.mark.django_db
def test_render_pdf_produces_bytes(tenant_schema, config_branch_manager):
    user, branch = config_branch_manager
    category = Category.objects.create(name="Cat", slug="cat3")
    unit = Unit.objects.create(name="Unit", short_name="u3")
    product = Product.objects.create(
        name="Item",
        slug="item",
        sku="IT-1",
        category=category,
        unit=unit,
        price="10.00",
    )
    stock = StockService.get_or_create_branch_stock(branch=branch, product=product)
    StockService.increment(
        stock_level_id=stock.id,
        quantity=Decimal("1"),
        movement_type="adjustment",
    )
    sale = CheckoutService.checkout(
        branch=branch,
        cashier=user,
        lines=[{"product": product, "quantity": Decimal("1"), "unit_price": "10.00"}],
        payments=[{"method": "cash", "amount": "10.00"}],
        idempotency_key="receipt-unit-3",
    )
    POSCheckoutReceiptConfig.objects.create()
    payload = ReceiptService.build_payload(sale)
    pdf = render_checkout_receipt_pdf(payload)
    assert pdf.startswith(b"%PDF")


@pytest.mark.django_db
def test_build_payload_transaction_time_uses_twelve_hour_format(
    tenant_schema, config_branch_manager
):
    user, branch = config_branch_manager
    category = Category.objects.create(name="Cat", slug="cat-time")
    unit = Unit.objects.create(name="Unit", short_name="u")
    product = Product.objects.create(
        name="Timer",
        slug="timer",
        sku="TM-1",
        category=category,
        unit=unit,
        price="5.00",
    )
    stock = StockService.get_or_create_branch_stock(branch=branch, product=product)
    StockService.increment(
        stock_level_id=stock.id,
        quantity=Decimal("1"),
        movement_type="adjustment",
    )
    sale = CheckoutService.checkout(
        branch=branch,
        cashier=user,
        lines=[{"product": product, "quantity": Decimal("1"), "unit_price": "5.00"}],
        payments=[{"method": "cash", "amount": "5.00"}],
        idempotency_key="receipt-time-1",
    )
    POSCheckoutReceiptConfig.objects.create()
    payload = ReceiptService.build_payload(sale)
    time_value = payload["transaction"]["time"]
    assert "AM" in time_value or "PM" in time_value
    assert ":" in time_value
