"""Tests for POS today's sales summary."""

from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.inventory.services.checkout import CheckoutService
from apps.inventory.services.stock import StockService


@pytest.fixture
def sale_product(tenant_schema):
    from apps.inventory.models import Category, Product, Unit

    category = Category.objects.create(name="Retail", slug="retail-ts")
    unit = Unit.objects.create(name="Piece", short_name="pc")
    product = Product.objects.create(
        name="Notebook",
        slug="notebook-ts",
        sku="NB-TS-001",
        category=category,
        unit=unit,
        price="25.00",
        selling_type="retail",
    )
    return product


@pytest.mark.django_db
def test_today_summary_api(tenant_domain, branch_manager_user, sale_product):
    user, branch = branch_manager_user
    stock = StockService.get_or_create_branch_stock(branch=branch, product=sale_product)
    StockService.increment(
        stock_level_id=stock.id,
        quantity=Decimal("10"),
        movement_type="adjustment",
    )
    CheckoutService.checkout(
        branch=branch,
        cashier=user,
        lines=[{"product": sale_product, "quantity": Decimal("2")}],
        payments=[{"method": "cash", "amount": "50.00"}],
        idempotency_key="today-summary-cash-1",
    )

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        f"/api/v1/pos/today-summary/?branch={branch.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    data = response.data["data"]
    assert data["transaction_count"] == 1
    assert data["total_sales"] == "50"
    assert data["items_sold"] == "2"
    assert data["avg_order_value"] == "50"
