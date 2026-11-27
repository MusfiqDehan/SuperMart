"""Branch-scope authorization tests for stock write paths.

These cover holes where `get_queryset()` scoped reads but the write path did
not, or where a `?action=` handler re-queried the bare model manager and so
skipped scoping entirely. A branch-A user must not be able to move, adjust or
request stock belonging to branch B, and a warehouse manager must not be able
to touch another warehouse.
"""

from decimal import Decimal
from uuid import uuid4

import pytest
from rest_framework.test import APIClient

from apps.access.models import Role, RolePermission, UserRole
from apps.inventory.models import (
    Category,
    Product,
    StockAdjustment,
    StockLevel,
    StockTransfer,
    StockTransferLine,
    Unit,
    Warehouse,
)
from apps.inventory.services.stock import StockService

HOST = "test-tenant.localhost"


def _grant(user, feature_key: str, level: str = "edit", branch=None, warehouse=None):
    """Attach a single-feature role, optionally scoped to a branch/warehouse."""
    role, _ = Role.objects.get_or_create(
        slug=f"scope_{feature_key}",
        defaults={"name": f"Scope {feature_key}", "is_system": False},
    )
    RolePermission.objects.get_or_create(
        role=role,
        feature_key=feature_key,
        defaults={"permission_level": level},
    )
    assignment, _ = UserRole.objects.get_or_create(
        user_id=user.id,
        role=role,
        defaults={"user_email": user.email, "branch": branch, "warehouse": warehouse},
    )
    if branch is not None and assignment.branch_id != branch.id:
        assignment.branch = branch
        assignment.save(update_fields=["branch"])
    if warehouse is not None and assignment.warehouse_id != warehouse.id:
        assignment.warehouse = warehouse
        assignment.save(update_fields=["warehouse"])
    return role


def _product(sku: str, branch, stock: str | None = None) -> Product:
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
    level = StockService.get_or_create_branch_stock(branch=branch, product=product)
    if stock is not None:
        StockService.adjust(stock_level_id=level.id, new_quantity=Decimal(stock))
    return product


def _transfer(
    source_branch, target_branch, product, quantity="5", approved=None
) -> StockTransfer:
    # ref_number is unique per row, so a uuid keeps the helper usable in loops.
    transfer = StockTransfer.objects.create(
        source_branch=source_branch,
        target_branch=target_branch,
        ref_number=f"TRF-{uuid4()}",
        status=StockTransfer.STATUS_PENDING,
    )
    StockTransferLine.objects.create(
        transfer=transfer,
        product=product,
        quantity_requested=Decimal(quantity),
        quantity_approved=(
            Decimal(approved) if approved is not None else Decimal(quantity)
        ),
    )
    return transfer


@pytest.mark.django_db
def test_branch_user_cannot_approve_foreign_branch_transfer(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    """The approve handler used to re-query the unscoped manager."""
    user, branch_a = branch_manager_user
    product = _product("TRF-APPROVE", branch_a)
    foreign = _transfer(second_branch, branch_a, product)
    _grant(user, "stock_transfer", "edit", branch=branch_a)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.patch(
        f"/api/v1/inventory/stock-transfers/{foreign.id}/?action=approve",
        {},
        format="json",
        HTTP_HOST=HOST,
    )

    assert response.status_code == 403
    foreign.refresh_from_db()
    assert foreign.status == StockTransfer.STATUS_PENDING


@pytest.mark.django_db
def test_branch_user_cannot_reject_or_ship_foreign_transfer(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    user, branch_a = branch_manager_user
    product = _product("TRF-REJECT", branch_a)
    _grant(user, "stock_transfer", "edit", branch=branch_a)

    client = APIClient()
    client.force_authenticate(user=user)
    for action in ("reject", "ship", "partial_approve"):
        transfer = _transfer(second_branch, branch_a, product)
        response = client.patch(
            f"/api/v1/inventory/stock-transfers/{transfer.id}/?action={action}",
            {"line_quantities": {}},
            format="json",
            HTTP_HOST=HOST,
        )
        assert response.status_code == 403, action
        transfer.refresh_from_db()
        assert transfer.status == StockTransfer.STATUS_PENDING


@pytest.mark.django_db
def test_branch_user_cannot_receive_delivery_meant_for_another_branch(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    """`receive` acts on the target, so branch A must not credit branch B.

    Modelled on the real workflow: a warehouse ships to branch B, and only
    branch B may post the receipt.
    """
    user, branch_a = branch_manager_user
    product = _product("TRF-RECV", branch_a)
    warehouse = Warehouse.objects.create(name="WH R", code="WHR")
    inbound = StockTransfer.objects.create(
        source_warehouse=warehouse,
        target_branch=second_branch,
        ref_number=f"TRF-{uuid4()}",
        status=StockTransfer.STATUS_IN_TRANSIT,
    )
    StockTransferLine.objects.create(
        transfer=inbound,
        product=product,
        quantity_requested=Decimal("5"),
        quantity_approved=Decimal("5"),
    )
    _grant(user, "stock_transfer", "edit", branch=branch_a)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.patch(
        f"/api/v1/inventory/stock-transfers/{inbound.id}/?action=receive",
        {},
        format="json",
        HTTP_HOST=HOST,
    )

    assert response.status_code == 403, response.data
    inbound.refresh_from_db()
    assert inbound.status == StockTransfer.STATUS_IN_TRANSIT
    # The destination's stock must be untouched.
    level = StockLevel.objects.filter(branch=second_branch, product=product).first()
    assert level is None or level.quantity == Decimal("0")


@pytest.mark.django_db
def test_branch_user_can_approve_own_outbound_transfer(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    """Positive control: raising stock from your own branch must still work."""
    user, branch_a = branch_manager_user
    # `approve` decrements the source, so the branch needs stock to give.
    product = _product("TRF-OWN", branch_a, stock="100")
    outbound = _transfer(branch_a, second_branch, product, quantity="5")
    _grant(user, "stock_transfer", "edit", branch=branch_a)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.patch(
        f"/api/v1/inventory/stock-transfers/{outbound.id}/?action=approve",
        {},
        format="json",
        HTTP_HOST=HOST,
    )

    assert response.status_code == 200, response.data
    outbound.refresh_from_db()
    assert outbound.status == StockTransfer.STATUS_IN_TRANSIT


@pytest.mark.django_db
def test_branch_user_cannot_adjust_foreign_branch_stock(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    user, branch_a = branch_manager_user
    product = _product("ADJ-FOREIGN", branch_a)
    _grant(user, "stock_adjustment", "edit", branch=branch_a)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.post(
        "/api/v1/inventory/stock-adjustments/",
        {
            "branch": str(second_branch.id),
            "product": str(product.id),
            "quantity_after": "999",
            "reason": "tamper",
        },
        format="json",
        HTTP_HOST=HOST,
    )

    assert response.status_code == 403, response.data
    assert not StockAdjustment.objects.filter(reason="tamper").exists()


@pytest.mark.django_db
def test_branch_user_can_adjust_own_branch_stock(
    tenant_domain, tenant_schema, branch_manager_user
):
    user, branch_a = branch_manager_user
    product = _product("ADJ-OWN", branch_a)
    _grant(user, "stock_adjustment", "edit", branch=branch_a)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.post(
        "/api/v1/inventory/stock-adjustments/",
        {
            "branch": str(branch_a.id),
            "product": str(product.id),
            "quantity_after": "42",
            "reason": "cycle count",
        },
        format="json",
        HTTP_HOST=HOST,
    )

    assert response.status_code == 201, response.data
    assert StockAdjustment.objects.filter(reason="cycle count").exists()


@pytest.mark.django_db
def test_branch_user_cannot_create_transfer_from_foreign_branch(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    user, branch_a = branch_manager_user
    product = _product("TRF-CREATE", branch_a)
    _grant(user, "stock_transfer", "edit", branch=branch_a)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.post(
        "/api/v1/inventory/stock-transfers/",
        {
            "transfer_type": StockTransfer.TYPE_BRANCH_BRANCH,
            "source_branch": str(second_branch.id),
            "target_branch": str(branch_a.id),
            "lines": [{"product": str(product.id), "quantity_requested": "1"}],
        },
        format="json",
        HTTP_HOST=HOST,
    )

    assert response.status_code == 403, response.data


@pytest.mark.django_db
def test_branch_user_cannot_request_stock_for_foreign_branch(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    user, branch_a = branch_manager_user
    product = _product("REQ-FOREIGN", branch_a)
    _grant(user, "inventory", "edit", branch=branch_a)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.post(
        "/api/v1/inventory/stock-requests/",
        {
            "request_type": "branch_transfer",
            "requesting_branch": str(second_branch.id),
            "lines": [{"product": str(product.id), "quantity_requested": "3"}],
        },
        format="json",
        HTTP_HOST=HOST,
    )

    assert response.status_code == 403, response.data


@pytest.mark.django_db
def test_warehouse_manager_cannot_approve_another_warehouses_transfer(
    tenant_domain, tenant_schema, branch_manager_user
):
    """Warehouse scoping is enforced on the warehouse axis."""
    from apps.branch.models import Branch

    user, branch_a = branch_manager_user
    product = _product("WH-TRANSFER", branch_a)
    other_branch = Branch.objects.create(name="Other B", code="OTHB")
    own_warehouse = Warehouse.objects.create(name="WH A", code="WHA")
    other_warehouse = Warehouse.objects.create(name="WH B", code="WHB")

    transfer = StockTransfer.objects.create(
        source_warehouse=other_warehouse,
        target_branch=other_branch,
        ref_number=f"TRF-{uuid4()}",
        status=StockTransfer.STATUS_PENDING,
    )
    StockTransferLine.objects.create(
        transfer=transfer,
        product=product,
        quantity_requested=Decimal("2"),
        quantity_approved=Decimal("2"),
    )
    _grant(user, "stock_transfer", "edit", warehouse=own_warehouse)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.patch(
        f"/api/v1/inventory/stock-transfers/{transfer.id}/?action=approve",
        {},
        format="json",
        HTTP_HOST=HOST,
    )

    assert response.status_code == 403
    transfer.refresh_from_db()
    assert transfer.status == StockTransfer.STATUS_PENDING


@pytest.mark.django_db
def test_warehouse_manager_cannot_assign_another_warehouses_manager(
    tenant_domain, tenant_schema, branch_manager_user
):
    user, _ = branch_manager_user
    own_warehouse = Warehouse.objects.create(name="WH Own", code="WHO")
    other_warehouse = Warehouse.objects.create(name="WH Other", code="WHOT")
    _grant(user, "warehouses", "edit", warehouse=own_warehouse)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.post(
        f"/api/v1/inventory/warehouses/{other_warehouse.id}/assign-manager/",
        {"user_id": str(user.id)},
        format="json",
        HTTP_HOST=HOST,
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_stock_level_quantity_is_not_writable_directly(
    tenant_domain, tenant_schema, branch_manager_user
):
    """`quantity` stays read-only; adjusting requires the adjustment endpoint."""
    user, branch_a = branch_manager_user
    product = _product("SL-RO", branch_a)
    level = StockLevel.objects.get(branch=branch_a, product=product)
    _grant(user, "inventory", "edit", branch=branch_a)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.patch(
        f"/api/v1/inventory/stock-levels/{level.id}/",
        {"quantity": "5000"},
        format="json",
        HTTP_HOST=HOST,
    )

    assert response.status_code == 200, response.data
    level.refresh_from_db()
    assert level.quantity != Decimal("5000")
