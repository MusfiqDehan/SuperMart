"""Unit tests for printer service formatters."""

import pytest

from apps.configuration.models import POSCheckoutReceiptConfig
from apps.configuration.services.pos_receipt import ReceiptService
from apps.configuration.services.printer import PrinterService
from apps.configuration.services.printer.constants import (
    FORMATTER_ESC_POS,
    FORMATTER_HTML,
    FORMATTER_JSON,
    FORMATTER_PDF,
    OUTPUT_A4,
    OUTPUT_DIGITAL,
    OUTPUT_EMAIL,
    OUTPUT_THERMAL,
)
from apps.configuration.services.receipt_dto import ReceiptData
from apps.inventory.models import Category, Product, Unit
from apps.inventory.services.checkout import CheckoutService
from apps.inventory.services.stock import StockService
from decimal import Decimal
from shared.responses.exceptions import DomainAPIException


def _sample_receipt() -> ReceiptData:
    return ReceiptData(
        sale_id="00000000-0000-0000-0000-000000000001",
        ref_number="INV-100",
        enabled_fields={"product_name": True, "grand_total": True},
        header={"text": "SuperMart"},
        transaction={"ref_number": "INV-100", "date": "2026-07-02", "time": "12:30:45"},
        lines=[{"serial": 1, "item": "Pen", "quantity": "1", "line_total": "5"}],
        totals={"grand_total": "5"},
    )


@pytest.mark.django_db
def test_printer_service_json_formatter():
    rendered = PrinterService.render(
        _sample_receipt(),
        output_channel=OUTPUT_DIGITAL,
        formatter=FORMATTER_JSON,
    )
    assert rendered.content_type == "application/json"
    assert b"INV-100" in rendered.body


@pytest.mark.django_db
def test_printer_service_escpos_formatter():
    rendered = PrinterService.render(
        _sample_receipt(),
        output_channel=OUTPUT_THERMAL,
        formatter=FORMATTER_ESC_POS,
    )
    assert rendered.body.startswith(b"\x1b\x40")
    assert b"INV-100" in rendered.body


@pytest.mark.django_db
def test_printer_service_html_formatter():
    rendered = PrinterService.render(
        _sample_receipt(),
        output_channel=OUTPUT_EMAIL,
        formatter=FORMATTER_HTML,
        validate_output=False,
    )
    assert rendered.content_type.startswith("text/html")
    assert b"INV-100" in rendered.body


@pytest.mark.django_db
def test_printer_service_pdf_formatter():
    rendered = PrinterService.render(
        _sample_receipt(),
        output_channel=OUTPUT_A4,
        formatter=FORMATTER_PDF,
    )
    assert rendered.content_type == "application/pdf"
    assert rendered.body.startswith(b"%PDF")


@pytest.mark.django_db
def test_disabled_output_channel_rejected():
    with pytest.raises(DomainAPIException):
        PrinterService.render(
            _sample_receipt(),
            output_channel=OUTPUT_EMAIL,
            formatter=FORMATTER_HTML,
            enabled_outputs={
                "email": False,
                "digital": True,
                "thermal": True,
                "a4": True,
            },
        )


@pytest.mark.django_db
def test_render_with_registered_device(tenant_schema, config_branch_manager):
    from apps.configuration.models import POSReceiptPrinterDevice

    user, branch = config_branch_manager
    category = Category.objects.create(name="Cat", slug="cat-device")
    unit = Unit.objects.create(name="Unit", short_name="u")
    product = Product.objects.create(
        name="Marker",
        slug="marker",
        sku="MK-1",
        category=category,
        unit=unit,
        price="4.00",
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
        lines=[{"product": product, "quantity": Decimal("1"), "unit_price": "4.00"}],
        payments=[{"method": "cash", "amount": "4.00"}],
        idempotency_key="device-render-1",
    )
    POSCheckoutReceiptConfig.objects.create()
    device = POSReceiptPrinterDevice.objects.create(
        branch=branch,
        name="Front Counter",
        device_key="front-counter",
        output_channel=OUTPUT_THERMAL,
        formatter=FORMATTER_ESC_POS,
        is_default=True,
    )
    receipt = ReceiptService.build_receipt_data(sale)
    rendered = PrinterService.render(
        receipt,
        profile=PrinterService.profile_from_device(device),
        enabled_outputs=ReceiptService.default_enabled_outputs(),
    )
    assert rendered.formatter == FORMATTER_ESC_POS
    assert rendered.body.startswith(b"\x1b\x40")
