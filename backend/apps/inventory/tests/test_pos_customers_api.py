"""API tests for POS customers."""

import pytest
from rest_framework.test import APIClient

from apps.inventory.models import Customer, LoyaltyAccount


def _make_customer(*, name, phone="", email="", branch=None):
    return Customer.objects.create(name=name, phone=phone, email=email, branch=branch)


@pytest.mark.django_db
def test_pos_customers_list_inline_points(
    tenant_domain, tenant_admin, branch_manager_user
):
    _, branch = branch_manager_user
    c1 = _make_customer(name="Miraz", phone="017111", branch=branch)
    account = LoyaltyAccount.objects.create(customer=c1, points_balance=120)
    assert account is not None
    _make_customer(name="No Points", branch=branch)

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/customers/?branch={branch.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    rows = {item["name"]: item for item in response.data["data"]["items"]}
    assert rows["Miraz"]["points"] == 120
    assert rows["No Points"]["points"] == 0


@pytest.mark.django_db
def test_pos_customers_search_by_name_phone_email(
    tenant_domain, tenant_admin, branch_manager_user
):
    _, branch = branch_manager_user
    _make_customer(name="Miraz Hossain", phone="0171112222", branch=branch)
    _make_customer(name="Sadia", phone="018000", email="sadia@mail.com", branch=branch)

    client = APIClient()
    client.force_authenticate(user=tenant_admin)

    by_name = client.get(
        f"/api/v1/pos/customers/?branch={branch.id}&search=miraz",
        HTTP_HOST="test-tenant.localhost",
    )
    assert {item["name"] for item in by_name.data["data"]["items"]} == {"Miraz Hossain"}

    by_phone = client.get(
        f"/api/v1/pos/customers/?branch={branch.id}&search=018000",
        HTTP_HOST="test-tenant.localhost",
    )
    assert {item["name"] for item in by_phone.data["data"]["items"]} == {"Sadia"}

    by_email = client.get(
        f"/api/v1/pos/customers/?branch={branch.id}&search=sadia@mail.com",
        HTTP_HOST="test-tenant.localhost",
    )
    assert {item["name"] for item in by_email.data["data"]["items"]} == {"Sadia"}


@pytest.mark.django_db
def test_pos_customers_loyalty_only_filter(
    tenant_domain, tenant_admin, branch_manager_user
):
    _, branch = branch_manager_user
    c1 = _make_customer(name="With Points", branch=branch)
    LoyaltyAccount.objects.create(customer=c1, points_balance=50)
    _make_customer(name="Zero Points", branch=branch)

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/customers/?branch={branch.id}&loyalty_only=true",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    names = {item["name"] for item in response.data["data"]["items"]}
    assert names == {"With Points"}


@pytest.mark.django_db
def test_pos_customers_create_auto_creates_loyalty_and_pins_branch(
    tenant_domain, tenant_schema, branch_manager_user
):
    user, branch = branch_manager_user
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.post(
        "/api/v1/pos/customers/",
        {"name": "New Customer", "phone": "019999"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 201
    customer = Customer.objects.get(name="New Customer")
    assert customer.branch_id == branch.id
    assert LoyaltyAccount.objects.filter(customer=customer).exists()
    assert LoyaltyAccount.objects.get(customer=customer).points_balance == 0
    assert response.data["data"]["points"] == 0


@pytest.mark.django_db
def test_pos_customers_create_foreign_branch_denied(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    user, _branch = branch_manager_user
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.post(
        "/api/v1/pos/customers/",
        {"name": "Foreign", "branch": str(second_branch.id)},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403
    assert not Customer.objects.filter(name="Foreign").exists()


@pytest.mark.django_db
def test_pos_customers_branch_user_sees_own_only(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    user, branch_a = branch_manager_user
    _make_customer(name="Own", branch=branch_a)
    _make_customer(name="Other", branch=second_branch)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        "/api/v1/pos/customers/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    names = {item["name"] for item in response.data["data"]["items"]}
    assert names == {"Own"}


@pytest.mark.django_db
def test_pos_customers_foreign_branch_detail_not_found(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    user, _branch = branch_manager_user
    customer = _make_customer(name="Other", branch=second_branch)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        f"/api/v1/pos/customers/{customer.id}/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 404


@pytest.mark.django_db
def test_pos_customers_update_own(tenant_domain, tenant_schema, branch_manager_user):
    user, branch = branch_manager_user
    customer = _make_customer(name="Old Name", branch=branch)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.patch(
        f"/api/v1/pos/customers/{customer.id}/",
        {"name": "New Name"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    customer.refresh_from_db()
    assert customer.name == "New Name"


@pytest.mark.django_db
def test_pos_customers_delete_own(tenant_domain, tenant_schema, branch_manager_user):
    user, branch = branch_manager_user
    customer = _make_customer(name="To Delete", branch=branch)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.delete(
        f"/api/v1/pos/customers/{customer.id}/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 204


@pytest.mark.django_db
def test_pos_customers_anonymous_denied(tenant_domain):
    client = APIClient()
    response = client.get(
        "/api/v1/pos/customers/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code in (401, 403)
