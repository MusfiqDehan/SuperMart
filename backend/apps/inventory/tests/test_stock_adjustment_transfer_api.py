"""API tests for stock adjustments and transfers."""

from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.access.models import Role, RolePermission, UserRole
from apps.inventory.models import (
    Category,
    Product,
    StockAdjustment,
    StockTransfer,
    Unit,
)
from apps.inventory.services.stock import StockService


def _grant(user, feature_key: str, level: str = "edit"):
    role = Role.objects.filter(slug=f"test_{feature_key}").first()
    if role is None:
        role = Role.objects.create(
            name=f"Test {feature_key}",
            slug=f"test_{feature_key}",
            is_system=False,
        )
        RolePermission.objects.create(
            role=role, feature_key=feature_key, permission_level=level
        )
    UserRole.objects.get_or_create(
        user_id=user.id,
        user_email=user.email,
        role=role,
        defaults={},
    )


def _product(branch, sku: str = "ADJ-001"):
    category = Category.objects.create(name=f"Cat-{sku}", slug=f"cat-{sku}")
    unit = Unit.objects.create(name=f"Unit-{sku}", short_name="u")
    product = Product.objects.create(
        name=f"Item-{sku}",
        slug=f"item-{sku}",
        sku=sku,
        category=category,
        unit=unit,
        price="10.00",
    )
    StockService.get_or_create_branch_stock(branch=branch, product=product)
    return product


@pytest.mark.django_db
def test_list_stock_adjustments_includes_display_fields(
    tenant_domain, tenant_schema, tenant_admin, branch_manager_user
):
    user, branch = branch_manager_user
    product = _product(branch)
    StockAdjustment.objects.create(
        branch=branch,
        product=product,
        quantity_before=Decimal("10"),
        quantity_after=Decimal("15"),
        reason="Cycle count",
        responsible_person=user,
    )
    _grant(tenant_admin, "stock_adjustment", "view")

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        "/api/v1/inventory/stock-adjustments/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    items = response.data["data"]["items"]
    assert len(items) >= 1
    row = items[0]
    assert row["product_name"] == product.name
    assert row["branch_name"] == branch.name
    assert "responsible_person_name" in row


@pytest.mark.django_db
def test_create_stock_adjustment(
    tenant_domain, tenant_schema, tenant_admin, branch_manager_user
):
    _, branch = branch_manager_user
    product = _product(branch, "ADJ-002")
    _grant(tenant_admin, "stock_adjustment", "edit")

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.post(
        "/api/v1/inventory/stock-adjustments/",
        {
            "branch": str(branch.id),
            "product": str(product.id),
            "quantity_after": "25",
            "reason": "Damaged goods write-off",
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 201
    data = response.data["data"]
    assert data["quantity_after"] == "25.000"
    assert data["reason"] == "Damaged goods write-off"
    assert data["product_name"] == product.name


@pytest.mark.django_db
def test_stock_adjustment_permission_denied(tenant_domain, tenant_schema, cashier_user):
    user, _branch = cashier_user
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        "/api/v1/inventory/stock-adjustments/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_list_stock_transfers(
    tenant_domain, tenant_schema, tenant_admin, branch_manager_user, second_branch
):
    user, branch_a = branch_manager_user
    product = _product(branch_a, "TRF-001")
    StockService.get_or_create_branch_stock(branch=second_branch, product=product)
    _grant(tenant_admin, "stock_transfer", "view")

    transfer = StockTransfer.objects.create(
        transfer_type=StockTransfer.TYPE_BRANCH_BRANCH,
        source_branch=branch_a,
        target_branch=second_branch,
        ref_number="TRF-TEST-001",
        status=StockTransfer.STATUS_PENDING,
        requested_by=user,
    )
    transfer.lines.create(product=product, quantity_requested=Decimal("5"))

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        "/api/v1/inventory/stock-transfers/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    items = response.data["data"]["items"]
    assert len(items) >= 1
    row = next(i for i in items if i["ref_number"] == "TRF-TEST-001")
    assert row["line_count"] == 1
    assert row["total_quantity_requested"] == "5.000"
    assert row["source_branch_name"] == branch_a.name


@pytest.mark.django_db
def test_create_and_approve_transfer(
    tenant_domain, tenant_schema, tenant_admin, branch_manager_user, second_branch
):
    _, branch_a = branch_manager_user
    product = _product(branch_a, "TRF-002")
    StockService.get_or_create_branch_stock(branch=second_branch, product=product)
    StockService.adjust(
        stock_level_id=StockService.get_or_create_branch_stock(
            branch=branch_a, product=product
        ).id,
        new_quantity=Decimal("100"),
        performed_by=tenant_admin,
    )
    _grant(tenant_admin, "stock_transfer", "edit")

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    create_resp = client.post(
        "/api/v1/inventory/stock-transfers/",
        {
            "transfer_type": "branch_branch",
            "source_branch": str(branch_a.id),
            "target_branch": str(second_branch.id),
            "notes": "Restock branch B",
            "lines": [{"product": str(product.id), "quantity_requested": "10"}],
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert create_resp.status_code == 201
    transfer_id = create_resp.data["data"]["id"]

    approve_resp = client.patch(
        f"/api/v1/inventory/stock-transfers/{transfer_id}/?action=approve",
        {},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert approve_resp.status_code == 200
    assert approve_resp.data["data"]["status"] == "in_transit"


@pytest.mark.django_db
def test_receive_transfer(
    tenant_domain, tenant_schema, tenant_admin, branch_manager_user, second_branch
):
    user, branch_a = branch_manager_user
    product = _product(branch_a, "TRF-003")
    StockService.get_or_create_branch_stock(branch=second_branch, product=product)
    StockService.adjust(
        stock_level_id=StockService.get_or_create_branch_stock(
            branch=branch_a, product=product
        ).id,
        new_quantity=Decimal("50"),
        performed_by=tenant_admin,
    )
    _grant(tenant_admin, "stock_transfer", "edit")

    transfer = StockTransfer.objects.create(
        transfer_type=StockTransfer.TYPE_BRANCH_BRANCH,
        source_branch=branch_a,
        target_branch=second_branch,
        ref_number="TRF-TEST-003",
        status=StockTransfer.STATUS_IN_TRANSIT,
        requested_by=user,
    )
    line = transfer.lines.create(product=product, quantity_requested=Decimal("5"))
    line.quantity_approved = Decimal("5")
    line.save(update_fields=["quantity_approved"])

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.patch(
        f"/api/v1/inventory/stock-transfers/{transfer.id}/?action=receive",
        {},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert response.data["data"]["status"] == "received"


@pytest.mark.django_db
def test_reject_transfer(
    tenant_domain, tenant_schema, tenant_admin, branch_manager_user, second_branch
):
    user, branch_a = branch_manager_user
    product = _product(branch_a, "TRF-004")
    _grant(tenant_admin, "stock_transfer", "edit")

    transfer = StockTransfer.objects.create(
        transfer_type=StockTransfer.TYPE_BRANCH_BRANCH,
        source_branch=branch_a,
        target_branch=second_branch,
        ref_number="TRF-TEST-004",
        status=StockTransfer.STATUS_PENDING,
        requested_by=user,
    )
    transfer.lines.create(product=product, quantity_requested=Decimal("3"))

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.patch(
        f"/api/v1/inventory/stock-transfers/{transfer.id}/?action=reject",
        {},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert response.data["data"]["status"] == "rejected"


@pytest.mark.django_db
def test_stock_transfer_permission_denied(tenant_domain, tenant_schema, cashier_user):
    user, _branch = cashier_user
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        "/api/v1/inventory/stock-transfers/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403
