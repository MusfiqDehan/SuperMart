"""API tests for dashboard sales insights from completed POS sales."""

from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.inventory.services.checkout import CheckoutService
from apps.inventory.services.stock import StockService


def _product_with_stock(branch, sku: str):
    from apps.inventory.models import Category, Product, Unit
    from apps.inventory.services.stock import StockService

    category = Category.objects.create(name=f"Cat-{sku}", slug=f"cat-{sku}")
    unit = Unit.objects.create(name=f"Unit-{sku}", short_name="u")
    product = Product.objects.create(
        name=f"Item-{sku}",
        slug=f"item-{sku}",
        sku=sku,
        category=category,
        unit=unit,
        price="25.00",
    )
    StockService.get_or_create_branch_stock(branch=branch, product=product)
    return product


@pytest.mark.django_db
def test_dashboard_sales_insights_returns_completed_pos_metrics(
    tenant_domain, tenant_admin, branch_manager_user
):
    user, branch = branch_manager_user
    product = _product_with_stock(branch, "DASH-SALE-1")
    stock = StockService.get_or_create_branch_stock(branch=branch, product=product)
    StockService.increment(
        stock_level_id=stock.id,
        quantity=Decimal("10"),
        movement_type="adjustment",
    )
    CheckoutService.checkout(
        branch=branch,
        cashier=user,
        lines=[{"product": product, "quantity": Decimal("2"), "unit_price": "25.00"}],
        payments=[{"method": "cash", "amount": "50.00"}],
        idempotency_key="dash-sales-1",
    )

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/inventory/dashboard/sales/?branch={branch.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    data = response.data["data"]
    assert data["overview"]["order_count"] >= 1
    assert Decimal(data["overview"]["total_sales"]) >= Decimal("50.00")
    assert len(data["recent_sales"]) >= 1
    assert len(data["top_products"]) >= 1
    assert data["top_products"][0]["product_sku"] == "DASH-SALE-1"
    assert len(data["sales_trend"]) >= 1


@pytest.mark.django_db
def test_dashboard_sales_insights_branch_scoped(
    tenant_domain, tenant_schema, cashier_user, second_branch
):
    user, branch_a = cashier_user
    product = _product_with_stock(branch_a, "DASH-SCOPE-1")
    stock = StockService.get_or_create_branch_stock(branch=branch_a, product=product)
    StockService.increment(
        stock_level_id=stock.id,
        quantity=Decimal("5"),
        movement_type="adjustment",
    )
    CheckoutService.checkout(
        branch=branch_a,
        cashier=user,
        lines=[{"product": product, "quantity": Decimal("1"), "unit_price": "10.00"}],
        payments=[{"method": "cash", "amount": "10.00"}],
        idempotency_key="dash-scope-own",
    )
    other_stock = StockService.get_or_create_branch_stock(
        branch=second_branch, product=product
    )
    StockService.increment(
        stock_level_id=other_stock.id,
        quantity=Decimal("5"),
        movement_type="adjustment",
    )
    CheckoutService.checkout(
        branch=second_branch,
        cashier=user,
        lines=[{"product": product, "quantity": Decimal("1"), "unit_price": "10.00"}],
        payments=[{"method": "cash", "amount": "10.00"}],
        idempotency_key="dash-scope-other",
    )

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        "/api/v1/inventory/dashboard/sales/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert response.data["data"]["overview"]["order_count"] == 1


@pytest.mark.django_db
def test_dashboard_sales_insights_anonymous_denied(tenant_domain):
    client = APIClient()
    response = client.get(
        "/api/v1/inventory/dashboard/sales/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code in (401, 403)
