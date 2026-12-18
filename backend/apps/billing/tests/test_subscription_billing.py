"""Tests for subscription billing service and payment callbacks."""

from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
from rest_framework.test import APIClient

from apps.billing.models import (
    Package,
    PaymentGateway,
    SoftwareProduct,
    TenantProductSubscription,
    TenantSubscriptionInvoice,
)
from apps.billing.services.subscription_billing import initiate_for_tenant


class _FakeRequest:
    scheme = "https"

    def get_host(self):
        return "test-tenant.localhost"


def _make_validated_result(
    amount="29.00",
    currency="USD",
    status_text="VALID",
    tran_id="SUB-TEST-ABC123",
    val_id="VAL123",
):
    return {
        "status": status_text,
        "amount": amount,
        "currency": currency,
        "tran_id": tran_id,
        "val_id": val_id,
    }


@pytest.mark.django_db
def test_free_package_activates_subscription_immediately(public_schema, tenant):
    product = SoftwareProduct.objects.create(name="SuperMart PoS", slug="supermart-pos")
    package = Package.objects.create(
        software_product=product,
        name="Free Trial",
        slug="trial",
        price_monthly=0,
        price_yearly=0,
        is_public=True,
    )

    gateway_url, tran_id, invoice = initiate_for_tenant(
        tenant=tenant,
        package_slug="trial",
        billing_cycle="monthly",
        request=_FakeRequest(),
    )

    assert gateway_url == ""
    assert invoice.status == TenantSubscriptionInvoice.STATUS_SUCCESS
    sub = TenantProductSubscription.objects.get(tenant=tenant, software_product=product)
    assert sub.status == TenantProductSubscription.STATUS_ACTIVE
    assert sub.package_id == package.id
    assert tran_id.startswith("TRIAL-")


def _create_pending_invoice(tenant, product, amount=Decimal("29.00")):
    return TenantSubscriptionInvoice.objects.create(
        tenant=tenant,
        software_product_slug=product.slug,
        package_slug="starter",
        tran_id="SUB-TEST-ABC123",
        amount=amount,
        currency="USD",
        status=TenantSubscriptionInvoice.STATUS_PENDING,
        billing_cycle="monthly",
        gateway_slug="sslcommerz",
    )


def _create_gateway(**credential_overrides):
    credentials = {"store_id": "store", "store_password": "pass"}
    credentials.update(credential_overrides)
    return PaymentGateway.objects.create(
        slug="sslcommerz",
        name="SSLCommerz",
        platform_credentials=credentials,
        is_sandbox=True,
        is_active=True,
    )


def test_subscription_ipn_marks_invoice_success(public_schema, tenant, tenant_domain):
    product = SoftwareProduct.objects.create(name="SuperMart PoS", slug="supermart-pos")
    Package.objects.create(
        software_product=product,
        name="Starter",
        slug="starter",
        price_monthly=29,
        is_public=True,
    )
    invoice = _create_pending_invoice(tenant, product)
    _create_gateway()

    with patch(
        "apps.billing.views.subscriptions.get_gateway"
    ) as mock_get_gateway:
        mock_get_gateway.return_value.validate.return_value = _make_validated_result()
        client = APIClient()
        response = client.post(
            "/api/v1/billing/subscription/ipn/",
            {"tran_id": invoice.tran_id, "status": "VALID", "val_id": "VAL123"},
            format="json",
            HTTP_HOST="localhost",
        )
    assert response.status_code == 200
    invoice.refresh_from_db()
    assert invoice.status == TenantSubscriptionInvoice.STATUS_SUCCESS
    assert invoice.validated_at is not None
    sub = TenantProductSubscription.objects.filter(tenant=tenant).first()
    assert sub is not None
    assert sub.status == TenantProductSubscription.STATUS_ACTIVE


@pytest.mark.django_db
def test_ipn_without_val_id_does_not_activate(public_schema, tenant, tenant_domain):
    """Forged success callbacks without a val_id must be rejected."""
    product = SoftwareProduct.objects.create(name="SuperMart PoS", slug="supermart-pos")
    Package.objects.create(
        software_product=product, name="Starter", slug="starter", price_monthly=29,
        is_public=True,
    )
    invoice = _create_pending_invoice(tenant, product)

    client = APIClient()
    response = client.post(
        "/api/v1/billing/subscription/ipn/",
        {"tran_id": invoice.tran_id, "status": "VALID"},
        format="json",
        HTTP_HOST="localhost",
    )
    assert response.status_code == 400
    invoice.refresh_from_db()
    assert invoice.status == TenantSubscriptionInvoice.STATUS_PENDING
    assert TenantProductSubscription.objects.filter(tenant=tenant).exists() is False


@pytest.mark.django_db
def test_ipn_with_unverifiable_val_id_is_rejected(
    public_schema, tenant, tenant_domain
):
    """A guessed val_id that the gateway rejects must never activate the plan."""
    product = SoftwareProduct.objects.create(name="SuperMart PoS", slug="supermart-pos")
    Package.objects.create(
        software_product=product, name="Starter", slug="starter", price_monthly=29,
        is_public=True,
    )
    invoice = _create_pending_invoice(tenant, product)
    _create_gateway()

    with patch("apps.billing.views.subscriptions.get_gateway") as mock_get_gateway:
        mock_service = MagicMock()
        mock_service.validate.return_value = _make_validated_result(status_text="FAILED")
        mock_get_gateway.return_value = mock_service
        client = APIClient()
        response = client.post(
            "/api/v1/billing/subscription/ipn/",
            {"tran_id": invoice.tran_id, "status": "VALID", "val_id": "GUESSED"},
            format="json",
            HTTP_HOST="localhost",
        )
    assert response.status_code == 400
    invoice.refresh_from_db()
    assert invoice.status == TenantSubscriptionInvoice.STATUS_PENDING
    assert (
        TenantProductSubscription.objects.filter(tenant=tenant).exists() is False
    )


@pytest.mark.django_db
def test_ipn_amount_mismatch_is_rejected(public_schema, tenant, tenant_domain):
    product = SoftwareProduct.objects.create(name="SuperMart PoS", slug="supermart-pos")
    Package.objects.create(
        software_product=product, name="Starter", slug="starter", price_monthly=29,
        is_public=True,
    )
    invoice = _create_pending_invoice(tenant, product)
    _create_gateway()

    with patch("apps.billing.views.subscriptions.get_gateway") as mock_get_gateway:
        mock_get_gateway.return_value.validate.return_value = _make_validated_result(
            amount="1.00"
        )
        client = APIClient()
        response = client.post(
            "/api/v1/billing/subscription/ipn/",
            {"tran_id": invoice.tran_id, "status": "VALID", "val_id": "VAL123"},
            format="json",
            HTTP_HOST="localhost",
        )
    assert response.status_code == 400
    invoice.refresh_from_db()
    assert invoice.status == TenantSubscriptionInvoice.STATUS_PENDING


@pytest.mark.django_db
def test_success_redirect_requires_validation(public_schema, tenant, tenant_domain):
    """The browser success redirect can no longer activate an unpaid invoice."""

    product = SoftwareProduct.objects.create(name="SuperMart PoS", slug="supermart-pos")
    Package.objects.create(
        software_product=product, name="Starter", slug="starter", price_monthly=29,
        is_public=True,
    )
    invoice = _create_pending_invoice(tenant, product)
    _create_gateway()

    with patch("apps.billing.views.subscriptions.get_gateway"):
        # No validation possible without val_id — must be rejected.
        client = APIClient()
        response = client.get(
            f"/api/v1/billing/subscription/success/?tran_id={invoice.tran_id}",
            HTTP_HOST="localhost",
        )
    assert response.status_code == 400
    invoice.refresh_from_db()
    assert invoice.status == TenantSubscriptionInvoice.STATUS_PENDING


@pytest.mark.django_db
def test_ipn_tran_id_mismatch_is_rejected(public_schema, tenant, tenant_domain):
    """A val_id belonging to a different transaction must never activate another invoice."""
    product = SoftwareProduct.objects.create(name="SuperMart PoS", slug="supermart-pos")
    Package.objects.create(
        software_product=product,
        name="Starter",
        slug="starter",
        price_monthly=29,
        is_public=True,
    )
    invoice = _create_pending_invoice(tenant, product)
    _create_gateway()

    with patch("apps.billing.views.subscriptions.get_gateway") as mock_get_gateway:
        mock_get_gateway.return_value.validate.return_value = _make_validated_result(
            tran_id="SUB-OTHER-999"
        )
        client = APIClient()
        response = client.post(
            "/api/v1/billing/subscription/ipn/",
            {"tran_id": invoice.tran_id, "status": "VALID", "val_id": "VAL123"},
            format="json",
            HTTP_HOST="localhost",
        )
    assert response.status_code == 400
    invoice.refresh_from_db()
    assert invoice.status == TenantSubscriptionInvoice.STATUS_PENDING
    assert TenantProductSubscription.objects.filter(tenant=tenant).exists() is False
