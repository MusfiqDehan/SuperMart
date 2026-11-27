"""The stock request -> fulfilment workflow.

Requirement: a branch manager/owner raises a request, and the warehouse manager
who owns the source warehouse sends the stock to that branch. `StockRequest` had
the right columns (`requesting_branch`, `source_warehouse`, a `fulfilled`
status) but no behaviour at all — no actions, no actor fields, and nothing that
ever converted a request into a transfer.
"""

from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.access.models import Role, RolePermission, UserRole
from apps.branch.models import Branch
from apps.inventory.models import (
    Category,
    Product,
    StockLevel,
    StockRequest,
    StockTransfer,
    Unit,
    Warehouse,
)
from apps.inventory.services.stock import StockService

HOST = "test-tenant.localhost"

WORKFLOW_FEATURES = ["inventory", "products", "stock_transfer", "stock_adjustment"]


def _grant(user, feature_key: str, level: str = "edit", branch=None, warehouse=None):
    role, _ = Role.objects.get_or_create(
        slug=f"wf_{feature_key}",
        defaults={"name": f"WF {feature_key}", "is_system": False},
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


def _product(sku: str) -> Product:
    category = Category.objects.create(name=f"C-{sku}", slug=f"c-{sku}")
    unit = Unit.objects.create(name=f"U-{sku}", short_name="u")
    return Product.objects.create(
        name=f"P-{sku}",
        slug=f"p-{sku}",
        sku=sku,
        category=category,
        unit=unit,
        price="10.00",
    )


def _warehouse_stock(warehouse, product, quantity: str):
    level = StockService.get_or_create_warehouse_stock(
        warehouse=warehouse, product=product
    )
    StockService.adjust(
        stock_level_id=level.id, new_quantity=Decimal(quantity), performed_by=None
    )
    return level


@pytest.fixture
def workflow(tenant_domain, inventory_features, tenant_schema, branch_manager_user):
    """A branch to reorder from, a warehouse that serves it, and its stock.

    The package is (re)applied here against the public schema and the refreshed
    Tenant is attached to the connection. `user_can` resolves the tenant from
    `connection.tenant`, so whichever instance is attached when the request runs
    is the one whose `features` gate every permission check — see
    `_resolve_current_tenant` in apps/access/services/permissions.py.
    """
    from django.contrib.auth import get_user_model
    from django.db import connection
    from django_tenants.utils import get_public_schema_name, schema_context

    from apps.tenancy.models import Tenant
    from apps.tenancy.services.features import set_tenant_features

    User = get_user_model()

    with schema_context(get_public_schema_name()):
        fresh_tenant = Tenant.objects.get(pk=tenant_schema.pk)
        set_tenant_features(fresh_tenant, set(WORKFLOW_FEATURES))
    connection.set_tenant(fresh_tenant)

    # The shared fixture returns (user, branch) in that order.
    branch_manager, branch_a = branch_manager_user
    branch_b = Branch.objects.get_or_create(name="WF B", code="WFB")[0]
    warehouse = Warehouse.objects.create(name="Central", code="WFC")
    # The warehouse serves branch B, which is what gives a warehouse manager
    # its branch scope.
    warehouse.branches.set([branch_b])
    product = _product("WF-001")
    _warehouse_stock(warehouse, product, "100")

    warehouse_manager = User.objects.create_user(
        email="wm@workflow.test", password="TestPass1!", full_name="WH Manager"
    )
    _grant(warehouse_manager, "inventory", "edit", warehouse=warehouse)
    return {
        "branch_a": branch_a,
        "branch_b": branch_b,
        "warehouse": warehouse,
        "product": product,
        "branch_manager": branch_manager,
        "warehouse_manager": warehouse_manager,
    }


def _create_request(client, branch, warehouse, product, quantity="10"):
    return client.post(
        "/api/v1/inventory/stock-requests/",
        {
            "request_type": "warehouse_fulfillment",
            "requesting_branch": str(branch.id),
            "source_warehouse": str(warehouse.id),
            "priority": "high",
            "lines": [{"product": str(product.id), "quantity_requested": quantity}],
        },
        format="json",
        HTTP_HOST=HOST,
    )


@pytest.mark.django_db
def test_branch_manager_raises_request(workflow):
    client = APIClient()
    client.force_authenticate(user=workflow["branch_manager"])
    _grant(workflow["branch_manager"], "inventory", "edit", branch=workflow["branch_a"])

    response = _create_request(
        client,
        workflow["branch_a"],
        workflow["warehouse"],
        workflow["product"],
    )

    assert response.status_code == 201, response.data
    data = response.data["data"]
    assert data["status"] == "pending"
    assert data["requested_by_email"] == workflow["branch_manager"].email


@pytest.mark.django_db
def test_warehouse_manager_sees_incoming_request(workflow):
    """The fulfilling side lists requests addressed to its warehouse."""
    raiser = APIClient()
    raiser.force_authenticate(user=workflow["branch_manager"])
    _grant(workflow["branch_manager"], "inventory", "edit", branch=workflow["branch_a"])
    created = _create_request(
        raiser, workflow["branch_a"], workflow["warehouse"], workflow["product"]
    )
    assert created.status_code == 201, created.data
    request_id = created.data["data"]["id"]

    fulfiller = APIClient()
    fulfiller.force_authenticate(user=workflow["warehouse_manager"])
    incoming = fulfiller.get(
        "/api/v1/inventory/stock-requests/?incoming=true", HTTP_HOST=HOST
    )
    assert incoming.status_code == 200
    assert [row["id"] for row in incoming.data["data"]["items"]] == [request_id]


@pytest.mark.django_db
def test_full_fulfilment_moves_stock_from_warehouse_to_branch(workflow):
    branch_a = workflow["branch_a"]
    branch_b = workflow["branch_b"]
    warehouse = workflow["warehouse"]
    product = workflow["product"]

    raiser = APIClient()
    raiser.force_authenticate(user=workflow["branch_manager"])
    _grant(workflow["branch_manager"], "inventory", "edit", branch=branch_a)
    # Receiving posts the transfer, which is gated on `stock_transfer`.
    _grant(
        workflow["branch_manager"], "stock_transfer", "edit", branch=branch_a
    )
    created = _create_request(raiser, branch_a, warehouse, product, quantity="25")
    request_id = created.data["data"]["id"]

    # The requesting branch approves its own request.
    approver = APIClient()
    approver.force_authenticate(user=workflow["branch_manager"])
    approved = approver.patch(
        f"/api/v1/inventory/stock-requests/{request_id}/?action=approve",
        {},
        format="json",
        HTTP_HOST=HOST,
    )
    assert approved.status_code == 200, approved.data
    assert approved.data["data"]["status"] == "approved"

    # The warehouse manager fulfils it.
    fulfiller = APIClient()
    fulfiller.force_authenticate(user=workflow["warehouse_manager"])
    fulfilled = fulfiller.patch(
        f"/api/v1/inventory/stock-requests/{request_id}/?action=fulfil",
        {},
        format="json",
        HTTP_HOST=HOST,
    )
    assert fulfilled.status_code == 200, fulfilled.data
    transfer = fulfilled.data["data"]["transfer"]
    assert transfer["transfer_type"] == StockTransfer.TYPE_WAREHOUSE_BRANCH
    assert transfer["status"] == StockTransfer.STATUS_IN_TRANSIT
    assert str(transfer["source_warehouse"]) == str(warehouse.id)
    assert str(transfer["target_branch"]) == str(branch_a.id)

    # Stock left the warehouse immediately; the branch credits on receipt.
    warehouse_level = StockLevel.objects.get(warehouse=warehouse, product=product)
    assert warehouse_level.quantity == Decimal("75")
    branch_level = StockLevel.objects.filter(branch=branch_a, product=product).first()
    assert branch_level is None or branch_level.quantity == Decimal("0")

    # The destination branch posts the receipt.
    received = raiser.patch(
        f"/api/v1/inventory/stock-transfers/{transfer['id']}/?action=receive",
        {},
        format="json",
        HTTP_HOST=HOST,
    )
    assert received.status_code == 200, received.data
    # Re-fetch: receiving creates the branch's stock level if it did not exist.
    branch_level = StockLevel.objects.get(branch=branch_a, product=product)
    assert branch_level.quantity == Decimal("25")

    stock_request = StockRequest.objects.get(pk=request_id)
    assert stock_request.status == StockRequest.STATUS_FULFILLED
    assert stock_request.fulfilled_by_id == workflow["warehouse_manager"].id
    assert stock_request.fulfilled_transfer_id == StockTransfer.objects.get(
        id=transfer["id"]
    ).id
    # branch_b is served by the warehouse but must be untouched by this request.
    other_level = StockLevel.objects.filter(branch=branch_b, product=product).first()
    assert other_level is None or other_level.quantity == Decimal("0")


@pytest.mark.django_db
def test_request_cannot_be_fulfilled_twice(workflow):
    branch_a = workflow["branch_a"]
    raiser = APIClient()
    raiser.force_authenticate(user=workflow["branch_manager"])
    _grant(workflow["branch_manager"], "inventory", "edit", branch=branch_a)
    request_id = _create_request(
        raiser, branch_a, workflow["warehouse"], workflow["product"]
    ).data["data"]["id"]

    fulfiller = APIClient()
    fulfiller.force_authenticate(user=workflow["warehouse_manager"])
    first = fulfiller.patch(
        f"/api/v1/inventory/stock-requests/{request_id}/?action=fulfil",
        {},
        format="json",
        HTTP_HOST=HOST,
    )
    assert first.status_code == 200, first.data

    second = fulfiller.patch(
        f"/api/v1/inventory/stock-requests/{request_id}/?action=fulfil",
        {},
        format="json",
        HTTP_HOST=HOST,
    )
    assert second.status_code == 409, second.data
    # Stock moved exactly once.
    level = StockLevel.objects.get(warehouse=workflow["warehouse"], product=workflow["product"])
    assert level.quantity == Decimal("90")
    assert StockTransfer.objects.filter(source_warehouse=workflow["warehouse"]).count() == 1


@pytest.mark.django_db
def test_branch_manager_cannot_fulfil_from_a_warehouse_they_do_not_own(workflow):
    branch_a = workflow["branch_a"]
    other_warehouse = Warehouse.objects.create(name="Not mine", code="NOTMINE")

    raiser = APIClient()
    raiser.force_authenticate(user=workflow["branch_manager"])
    _grant(workflow["branch_manager"], "inventory", "edit", branch=branch_a)
    request_id = _create_request(
        raiser, branch_a, other_warehouse, workflow["product"]
    ).data["data"]["id"]

    fulfiller = APIClient()
    fulfiller.force_authenticate(user=workflow["warehouse_manager"])
    response = fulfiller.patch(
        f"/api/v1/inventory/stock-requests/{request_id}/?action=fulfil",
        {},
        format="json",
        HTTP_HOST=HOST,
    )
    # Outside both their branch and warehouse scope, so it is hidden entirely.
    assert response.status_code in (403, 404), response.data


@pytest.mark.django_db
def test_warehouse_manager_cannot_approve_another_branches_request(workflow):
    """Approval belongs to the raising branch, not to the fulfiller."""
    branch_a = workflow["branch_a"]
    raiser = APIClient()
    raiser.force_authenticate(user=workflow["branch_manager"])
    _grant(workflow["branch_manager"], "inventory", "edit", branch=branch_a)
    request_id = _create_request(
        raiser, branch_a, workflow["warehouse"], workflow["product"]
    ).data["data"]["id"]

    fulfiller = APIClient()
    fulfiller.force_authenticate(user=workflow["warehouse_manager"])
    response = fulfiller.patch(
        f"/api/v1/inventory/stock-requests/{request_id}/?action=approve",
        {},
        format="json",
        HTTP_HOST=HOST,
    )
    # Either denied outright, or the request is outside their branch scope.
    assert response.status_code in (403, 404), response.data


@pytest.mark.django_db
def test_reject_stops_fulfilment(workflow):
    branch_a = workflow["branch_a"]
    raiser = APIClient()
    raiser.force_authenticate(user=workflow["branch_manager"])
    _grant(workflow["branch_manager"], "inventory", "edit", branch=branch_a)
    request_id = _create_request(
        raiser, branch_a, workflow["warehouse"], workflow["product"]
    ).data["data"]["id"]

    rejected = raiser.patch(
        f"/api/v1/inventory/stock-requests/{request_id}/?action=reject",
        {},
        format="json",
        HTTP_HOST=HOST,
    )
    assert rejected.status_code == 200, rejected.data
    assert rejected.data["data"]["status"] == "rejected"

    fulfiller = APIClient()
    fulfiller.force_authenticate(user=workflow["warehouse_manager"])
    response = fulfiller.patch(
        f"/api/v1/inventory/stock-requests/{request_id}/?action=fulfil",
        {},
        format="json",
        HTTP_HOST=HOST,
    )
    assert response.status_code == 400, response.data
    level = StockLevel.objects.get(
        warehouse=workflow["warehouse"], product=workflow["product"]
    )
    assert level.quantity == Decimal("100")
