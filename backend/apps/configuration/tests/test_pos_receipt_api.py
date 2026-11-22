"""API tests for POS checkout receipt configuration and reprint."""

import pytest
from rest_framework.test import APIClient

from apps.configuration.models import (
    POSCheckoutReceiptBranchConfig,
    POSCheckoutReceiptConfig,
)
from apps.inventory.models import Category, Product, Unit
from apps.inventory.services.checkout import CheckoutService
from apps.inventory.services.stock import StockService
from decimal import Decimal

CONFIG_URL = "/api/v1/configuration/pos/checkout/receipt/"


@pytest.mark.django_db
def test_receipt_config_get_default_lazy_created(tenant_domain, config_tenant_admin):
    assert not POSCheckoutReceiptConfig.objects.exists()
    client = APIClient()
    client.force_authenticate(user=config_tenant_admin)
    response = client.get(CONFIG_URL, HTTP_HOST="test-tenant.localhost")
    assert response.status_code == 200
    data = response.data["data"]
    assert len(data["available_fields"]) > 10
    assert len(data["available_outputs"]) == 4
    assert "line_serial" in data["enabled_fields"]
    assert "thermal" in data["enabled_outputs"]
    assert POSCheckoutReceiptConfig.objects.count() == 1


@pytest.mark.django_db
def test_receipt_config_patch_tenant_admin_base(tenant_domain, config_tenant_admin):
    client = APIClient()
    client.force_authenticate(user=config_tenant_admin)
    response = client.patch(
        CONFIG_URL,
        {"return_policy_text": "No returns after 7 days."},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert response.data["data"]["return_policy_text"] == "No returns after 7 days."


@pytest.mark.django_db
def test_receipt_config_patch_branch_manager_own_branch(
    tenant_domain, config_branch_manager
):
    user, branch = config_branch_manager
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.patch(
        f"{CONFIG_URL}?branch={branch.id}",
        {"enabled_fields": {"customer_email": False}},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert response.data["data"]["enabled_fields"]["customer_email"] is False
    assert POSCheckoutReceiptBranchConfig.objects.filter(branch=branch).exists()


@pytest.mark.django_db
def test_receipt_config_patch_branch_manager_foreign_denied(
    tenant_domain, config_branch_manager, config_second_branch
):
    user, _branch = config_branch_manager
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.patch(
        f"{CONFIG_URL}?branch={config_second_branch.id}",
        {"enabled_fields": {"customer_email": False}},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_receipt_config_branch_manager_cannot_patch_base(
    tenant_domain, config_branch_manager
):
    user, _branch = config_branch_manager
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.patch(
        CONFIG_URL,
        {"return_policy_text": "Denied"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_reprint_json_and_pdf(tenant_domain, config_branch_manager):
    user, branch = config_branch_manager
    category = Category.objects.create(name="Cat", slug="cat-api")
    unit = Unit.objects.create(name="Unit", short_name="u")
    product = Product.objects.create(
        name="Pen",
        slug="pen",
        sku="PEN-1",
        category=category,
        unit=unit,
        price="5.00",
    )
    stock = StockService.get_or_create_branch_stock(branch=branch, product=product)
    StockService.increment(
        stock_level_id=stock.id,
        quantity=Decimal("3"),
        movement_type="adjustment",
    )
    sale = CheckoutService.checkout(
        branch=branch,
        cashier=user,
        lines=[{"product": product, "quantity": Decimal("1"), "unit_price": "5.00"}],
        payments=[{"method": "cash", "amount": "5.00"}],
        idempotency_key="reprint-api-1",
    )
    POSCheckoutReceiptConfig.objects.create()

    client = APIClient()
    client.force_authenticate(user=user)
    json_resp = client.get(
        f"{CONFIG_URL}{sale.id}/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert json_resp.status_code == 200
    assert json_resp.data["data"]["format"] == "json"
    assert json_resp.data["data"]["lines"]

    pdf_resp = client.get(
        f"{CONFIG_URL}{sale.id}/pdf/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp["Content-Type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF")

    html_resp = client.get(
        f"{CONFIG_URL}{sale.id}/html/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert html_resp.status_code == 200
    assert "text/html" in html_resp["Content-Type"]
    assert b"<html>" in html_resp.content

    escpos_resp = client.get(
        f"{CONFIG_URL}{sale.id}/escpos/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert escpos_resp.status_code == 200
    assert escpos_resp.content.startswith(b"\x1b\x40")


@pytest.mark.django_db
def test_reprint_foreign_branch_denied(
    tenant_domain, config_branch_manager, config_second_branch
):
    user, branch = config_branch_manager
    category = Category.objects.create(name="Cat", slug="cat-foreign")
    unit = Unit.objects.create(name="Unit", short_name="u")
    product = Product.objects.create(
        name="Pad",
        slug="pad",
        sku="PAD-1",
        category=category,
        unit=unit,
        price="3.00",
    )
    other_stock = StockService.get_or_create_branch_stock(
        branch=config_second_branch, product=product
    )
    StockService.increment(
        stock_level_id=other_stock.id,
        quantity=Decimal("2"),
        movement_type="adjustment",
    )
    sale = CheckoutService.checkout(
        branch=config_second_branch,
        cashier=user,
        lines=[{"product": product, "quantity": Decimal("1"), "unit_price": "3.00"}],
        payments=[{"method": "cash", "amount": "3.00"}],
        idempotency_key="reprint-foreign-1",
    )
    POSCheckoutReceiptConfig.objects.create()

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        f"{CONFIG_URL}{sale.id}/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_checkout_response_includes_receipt(tenant_domain, config_branch_manager):
    user, branch = config_branch_manager
    category = Category.objects.create(name="Cat", slug="cat-checkout")
    unit = Unit.objects.create(name="Unit", short_name="u")
    product = Product.objects.create(
        name="Notebook",
        slug="notebook",
        sku="NB-1",
        category=category,
        unit=unit,
        price="12.00",
    )
    stock = StockService.get_or_create_branch_stock(branch=branch, product=product)
    StockService.increment(
        stock_level_id=stock.id,
        quantity=Decimal("4"),
        movement_type="adjustment",
    )
    POSCheckoutReceiptConfig.objects.create()

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.post(
        "/api/v1/pos/checkout/",
        {
            "branch": str(branch.id),
            "lines": [
                {"product": str(product.id), "quantity": "1", "unit_price": "12.00"}
            ],
            "payments": [{"method": "cash", "amount": "12.00"}],
            "idempotency_key": "checkout-receipt-embed",
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 201
    data = response.data["data"]
    assert "receipt" in data
    # Checkout does not pay the cost of a server-side print render
    # (render_preview=False); clients build the render from the structured
    # JSON receipt. The success envelope omits null fields, so the key is
    # absent rather than null.
    assert "receipt_render" not in data
    assert data["receipt"]["format"] == "json"
    assert data["receipt"]["lines"]
