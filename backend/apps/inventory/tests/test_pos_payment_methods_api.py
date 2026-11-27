"""API tests for POS payment methods."""

import pytest
from rest_framework.test import APIClient

from apps.inventory.models import PaymentMethod


def _make_method(
    *, code, label, branch=None, is_active=True, gateway_slug="", sort_order=0
):
    return PaymentMethod.objects.create(
        code=code,
        label=label,
        icon="",
        color="",
        modal_target="",
        width="",
        gateway_slug=gateway_slug,
        is_active=is_active,
        sort_order=sort_order,
        branch=branch,
    )


@pytest.mark.django_db
def test_payment_methods_branch_user_sees_global_and_own(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    user, branch_a = branch_manager_user
    _make_method(code="cash", label="Cash", branch=None)
    _make_method(code="card", label="Card", branch=branch_a)
    _make_method(code="crypto", label="Crypto", branch=second_branch)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        "/api/v1/pos/payment-methods/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    codes = {item["code"] for item in response.data["data"]["items"]}
    assert codes == {"cash", "card"}
    assert "crypto" not in codes


@pytest.mark.django_db
def test_payment_methods_search_by_label_or_code(
    tenant_domain, tenant_admin, branch_manager_user
):
    _, branch = branch_manager_user
    _make_method(code="cash", label="Cash", branch=None)
    _make_method(code="card", label="Credit Card", branch=branch)

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        "/api/v1/pos/payment-methods/?search=cash",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert {item["code"] for item in response.data["data"]["items"]} == {"cash"}


@pytest.mark.django_db
def test_payment_methods_filter_active(
    tenant_domain, tenant_admin, branch_manager_user
):
    _, branch = branch_manager_user
    _make_method(code="cash", label="Cash", branch=None, is_active=True)
    _make_method(code="cheque", label="Cheque", branch=None, is_active=False)

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        "/api/v1/pos/payment-methods/?active=true",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert {item["code"] for item in response.data["data"]["items"]} == {"cash"}


@pytest.mark.django_db
def test_payment_methods_filter_gateway_slug(
    tenant_domain, tenant_admin, branch_manager_user
):
    _make_method(code="cash", label="Cash", branch=None, gateway_slug="")
    _make_method(
        code="sslcommerz", label="SSLCommerz", branch=None, gateway_slug="sslcommerz"
    )

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        "/api/v1/pos/payment-methods/?gateway_slug=sslcommerz",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    assert {item["code"] for item in response.data["data"]["items"]} == {"sslcommerz"}


@pytest.mark.django_db
def test_payment_methods_create_own_branch(
    tenant_domain, tenant_schema, branch_manager_user
):
    user, branch = branch_manager_user
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.post(
        "/api/v1/pos/payment-methods/",
        {
            "code": "mobile",
            "label": "Mobile Banking",
            "branch": str(branch.id),
            "config_schema": {"wallet": {"type": "string"}},
            "config": {"wallet": "01700000000"},
        },
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 201
    method = PaymentMethod.objects.get(code="mobile")
    assert method.branch_id == branch.id
    assert method.config["wallet"] == "01700000000"


@pytest.mark.django_db
def test_payment_methods_create_foreign_branch_denied(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    user, _branch = branch_manager_user
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.post(
        "/api/v1/pos/payment-methods/",
        {"code": "mobile", "label": "Mobile Banking", "branch": str(second_branch.id)},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 403
    assert not PaymentMethod.objects.filter(code="mobile").exists()


@pytest.mark.django_db
def test_payment_methods_foreign_branch_detail_not_found(
    tenant_domain, tenant_schema, branch_manager_user, second_branch
):
    user, _branch = branch_manager_user
    method = _make_method(code="crypto", label="Crypto", branch=second_branch)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(
        f"/api/v1/pos/payment-methods/{method.id}/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 404


@pytest.mark.django_db
def test_payment_methods_update_own_branch(
    tenant_domain, tenant_schema, branch_manager_user
):
    user, branch = branch_manager_user
    method = _make_method(code="card", label="Card", branch=branch)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.patch(
        f"/api/v1/pos/payment-methods/{method.id}/",
        {"label": "Credit Card"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    method.refresh_from_db()
    assert method.label == "Credit Card"


@pytest.mark.django_db
def test_payment_methods_delete_own_branch(
    tenant_domain, tenant_schema, branch_manager_user
):
    user, branch = branch_manager_user
    method = _make_method(code="card", label="Card", branch=branch)

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.delete(
        f"/api/v1/pos/payment-methods/{method.id}/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 204


@pytest.mark.django_db
def test_payment_methods_global_unique_code(tenant_domain, tenant_admin):
    _make_method(code="cash", label="Cash", branch=None)
    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.post(
        "/api/v1/pos/payment-methods/",
        {"code": "cash", "label": "Cash Again"},
        format="json",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 400


@pytest.mark.django_db
def test_payment_methods_tenant_admin_branch_filter(
    tenant_domain, tenant_admin, branch_manager_user, second_branch
):
    _, branch_a = branch_manager_user
    _make_method(code="card", label="Card", branch=branch_a)
    _make_method(code="crypto", label="Crypto", branch=second_branch)

    client = APIClient()
    client.force_authenticate(user=tenant_admin)
    response = client.get(
        f"/api/v1/pos/payment-methods/?branch={branch_a.id}",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code == 200
    codes = {item["code"] for item in response.data["data"]["items"]}
    assert "card" in codes
    assert "crypto" not in codes


@pytest.mark.django_db
def test_payment_methods_anonymous_denied(tenant_domain):
    client = APIClient()
    response = client.get(
        "/api/v1/pos/payment-methods/",
        HTTP_HOST="test-tenant.localhost",
    )
    assert response.status_code in (401, 403)
