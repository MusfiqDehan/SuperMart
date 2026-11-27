"""API tests for POS order list search/filter and branch scoping."""

from datetime import timedelta

from django.utils import timezone

import pytest
from rest_framework.test import APIClient

from apps.inventory.models import Customer, Sale
from apps.inventory.utils import generate_ref_number


def _make_sale(
    *,
    branch,
    customer=None,
    status=Sale.STATUS_COMPLETED,
    ref=None,
    created_at=None,
    total="10.00",
):
    sale = Sale.objects.create(
        branch=branch,
        customer=customer,
        status=status,
        subtotal=total,
        tax="0",
        discount="0",
        total=total,
        ref_number=ref or generate_ref_number("SALE"),
    )
    if created_at is not None:
        Sale.objects.filter(pk=sale.pk).update(created_at=created_at)
        sale.refresh_from_db()
    return sale


@pytest.mark.django_db
def test_pos_orders_search_by_ref_number(
    tenant_domain, tenant_admin, branch_manager_user
):
    _, branch = branch_manager_user
    _make_sale(branch=branch, ref="INV-3001")
    _make_sale(branch=branch, ref="INV-3002")

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/orders/?branch={branch.id}&search=INV-3001",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    refs = {item["ref_number"] for item in response.data["data"]["items"]}
    assert refs == {"INV-3001"}


@pytest.mark.django_db
def test_pos_orders_search_by_customer_name(
    tenant_domain, tenant_admin, branch_manager_user
):
    _, branch = branch_manager_user
    customer = Customer.objects.create(name="Miraz Hossain", branch=branch)
    _make_sale(branch=branch, customer=customer, ref="INV-CUST-1")
    _make_sale(branch=branch, ref="INV-CUST-2")

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/orders/?branch={branch.id}&search=miraz",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    refs = {item["ref_number"] for item in response.data["data"]["items"]}
    assert refs == {"INV-CUST-1"}


@pytest.mark.django_db
def test_pos_orders_filter_by_status(tenant_domain, tenant_admin, branch_manager_user):
    _, branch = branch_manager_user
    _make_sale(branch=branch, status=Sale.STATUS_COMPLETED, ref="ORD-S-1")
    _make_sale(branch=branch, status=Sale.STATUS_CANCELLED, ref="ORD-S-2")

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/orders/?branch={branch.id}&status=completed",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    refs = {item["ref_number"] for item in response.data["data"]["items"]}
    assert refs == {"ORD-S-1"}


@pytest.mark.django_db
def test_pos_orders_filter_by_date_range(
    tenant_domain, tenant_admin, branch_manager_user
):
    _, branch = branch_manager_user
    now = timezone.now()
    _make_sale(branch=branch, ref="ORD-D-1", created_at=now - timedelta(days=10))
    _make_sale(branch=branch, ref="ORD-D-2", created_at=now - timedelta(days=1))

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/orders/?branch={branch.id}"
        f"&from={(now - timedelta(days=2)).date().isoformat()}"
        f"&to={now.date().isoformat()}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    refs = {item["ref_number"] for item in response.data["data"]["items"]}
    assert refs == {"ORD-D-2"}


@pytest.mark.django_db
def test_pos_orders_branch_user_sees_own_only(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    user, branch_a = branch_manager_user
    _make_sale(branch=branch_a, ref="OWN-ORD-1")
    _make_sale(branch=second_branch, ref="OTHER-ORD-1")

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        "/api/v1/pos/orders/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    refs = {item["ref_number"] for item in response.data["data"]["items"]}
    assert refs == {"OWN-ORD-1"}


@pytest.mark.django_db
def test_pos_orders_tenant_admin_all_branches(
    tenant_domain, tenant_admin, branch_manager_user, second_branch
):
    _, branch_a = branch_manager_user
    _make_sale(branch=branch_a, ref="ALL-ORD-1")
    _make_sale(branch=second_branch, ref="ALL-ORD-2")

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        "/api/v1/pos/orders/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    refs = {item["ref_number"] for item in response.data["data"]["items"]}
    assert refs == {"ALL-ORD-1", "ALL-ORD-2"}


@pytest.mark.django_db
def test_pos_orders_foreign_branch_detail_not_found(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    user, _branch = branch_manager_user
    sale = _make_sale(branch=second_branch, ref="FOREIGN-ORD-1")

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        f"/api/v1/pos/orders/{sale.id}/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 404


@pytest.mark.django_db
def test_pos_orders_list_includes_display_fields(
    tenant_domain, tenant_admin, branch_manager_user
):
    _, branch = branch_manager_user
    customer = Customer.objects.create(name="POS Buyer", branch=branch)
    _make_sale(branch=branch, customer=customer, ref="ORD-DISP-1", total="150.00")

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/orders/?branch={branch.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    item = response.data["data"]["items"][0]
    assert item["ref_number"] == "ORD-DISP-1"
    assert item["customer_name"] == "POS Buyer"
    assert item["branch_name"] == branch.name
    assert item["payment_status"] in {"paid", "unpaid", "partial"}


@pytest.mark.django_db
def test_pos_orders_cursor_pagination(tenant_domain, tenant_admin, branch_manager_user):
    _, branch = branch_manager_user
    for index in range(12):
        _make_sale(branch=branch, ref=f"ORD-PAGE-{index:02d}")

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    first = client.get(
        f"/api/v1/pos/orders/?branch={branch.id}&page_size=10",
        HTTP_HOST="test-tenant.localhost",
    )
    assert first.status_code == 200
    pagination = first.data["data"]["pagination"]
    assert len(first.data["data"]["items"]) == 10
    assert pagination["page_size"] == 10
    assert pagination["has_next"] is True

    next_cursor = pagination["next_cursor"]
    second = client.get(
        f"/api/v1/pos/orders/?branch={branch.id}&page_size=10&cursor={next_cursor}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert second.status_code == 200
    assert len(second.data["data"]["items"]) == 2
    assert second.data["data"]["pagination"]["has_next"] is False


@pytest.mark.django_db
def test_pos_orders_anonymous_denied(tenant_domain):
    client = APIClient()
    response = client.get(
        "/api/v1/pos/orders/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code in (401, 403)
