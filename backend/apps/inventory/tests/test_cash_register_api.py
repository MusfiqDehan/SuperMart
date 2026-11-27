"""Tests for branch cash register and checkout sync."""

from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.inventory.models import CashRegister, CashRegisterMovement, SalePayment
from apps.inventory.services.cash_register import CashRegisterService
from apps.inventory.services.checkout import CheckoutService
from apps.inventory.services.stock import StockService


@pytest.fixture
def sale_product(tenant_schema):
    from apps.inventory.models import Category, Product, Unit

    category = Category.objects.create(name="Retail", slug="retail-cr")
    unit = Unit.objects.create(name="Piece", short_name="pc")
    product = Product.objects.create(
        name="Notebook",
        slug="notebook-cr",
        sku="NB-CR-001",
        category=category,
        unit=unit,
        price="25.00",
        selling_type="retail",
    )
    return product


@pytest.mark.django_db
def test_open_shift_and_manual_movement(
    tenant_domain, branch_manager_user, sale_product
):
    user, branch = branch_manager_user
    client = APIClient()
    client.force_authenticate(user=user)

    open_response = client.post(
        "/api/v1/pos/cash-register/open/",
        {"branch": str(branch.id), "opening_float": "100.00"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert open_response.status_code == 200
    assert open_response.data["data"]["balance"] == "100"
    assert open_response.data["data"]["is_open"] is True

    movement_response = client.post(
        "/api/v1/pos/cash-register/movements/",
        {
            "branch": str(branch.id),
            "movement_type": "cash_in",
            "amount": "50.00",
            "note": "Petty cash",
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert movement_response.status_code == 200
    assert movement_response.data["data"]["balance"] == "150"


@pytest.mark.django_db
def test_checkout_cash_payment_updates_register(
    tenant_domain, branch_manager_user, sale_product
):
    user, branch = branch_manager_user
    stock = StockService.get_or_create_branch_stock(branch=branch, product=sale_product)
    StockService.increment(
        stock_level_id=stock.id,
        quantity=Decimal("10"),
        movement_type="adjustment",
    )

    CashRegisterService.open_shift(
        branch=branch,
        opening_float=Decimal("100"),
        user=user,
    )

    sale = CheckoutService.checkout(
        branch=branch,
        cashier=user,
        lines=[{"product": sale_product, "quantity": Decimal("2")}],
        payments=[{"method": SalePayment.METHOD_CASH, "amount": "50.00"}],
        idempotency_key="cash-register-checkout-1",
    )

    register = CashRegister.objects.get(branch=branch)
    assert register.balance == Decimal("150.00")
    assert register.movements.filter(
        movement_type=CashRegisterMovement.TYPE_SALE,
        sale=sale,
    ).exists()


@pytest.mark.django_db
def test_cash_register_status_api(tenant_domain, branch_manager_user):
    user, branch = branch_manager_user
    client = APIClient()
    client.force_authenticate(user=user)

    response = client.get(
        f"/api/v1/pos/cash-register/?branch={branch.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert "balance" in response.data["data"]
