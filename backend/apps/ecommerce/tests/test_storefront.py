from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework.test import APIClient

from apps.access.models import Role, UserRole
from apps.billing.models import PaymentTransaction
from apps.ecommerce.models import EcommerceOrder, StorefrontSettings
from apps.ecommerce.services.cart import add_item, get_or_create_cart
from apps.ecommerce.services.checkout import (
    expire_pending_order,
    place_order,
    release_order_stock,
)
from apps.ecommerce.services.payments import handle_gateway_callback
from apps.inventory.models import Category, Product, StockMovement, Unit
from apps.inventory.services.stock import StockService
from apps.tenancy.models import Domain, Tenant
from shared.cache.helpers import invalidate_tenant_features

User = get_user_model()
HOST = "test-tenant.localhost"


@pytest.fixture
def ecommerce_features(tenant):
    keys = {
        "storefront": {"enabled": True, "force_enable": True},
        "ecommerce_products": {"enabled": True, "force_enable": True},
        "ecommerce_orders": {"enabled": True, "force_enable": True},
        "ecommerce_customers": {"enabled": True, "force_enable": True},
        "ecommerce_cart": {"enabled": True, "force_enable": True},
        "ecommerce_checkout": {"enabled": True, "force_enable": True},
        "ecommerce_wishlist": {"enabled": True, "force_enable": True},
        "ecommerce_reviews": {"enabled": True, "force_enable": True},
        "products": {"enabled": True, "force_enable": True},
        "inventory": {"enabled": True, "force_enable": True},
        "branches": {"enabled": True, "force_enable": True},
    }
    with schema_context(get_public_schema_name()):
        Tenant.objects.filter(pk=tenant.pk).update(
            features=keys, landing_page_enabled=True, status="trial"
        )
        Domain.objects.get_or_create(
            domain=HOST,
            defaults={"tenant": tenant, "is_primary": True},
        )
    invalidate_tenant_features(tenant.id)
    return tenant


@pytest.fixture
def storefront_catalog(tenant_schema, ecommerce_features):
    from apps.branch.models import Branch

    branch, _ = Branch.objects.get_or_create(
        code="MAIN", defaults={"name": "Main", "status": "active"}
    )
    unit = Unit.objects.create(name="Piece", short_name="pcs")
    category = Category.objects.create(name="Grocery", slug="grocery")
    product = Product.objects.create(
        name="Rice",
        slug="rice",
        sku="RICE-1",
        category=category,
        unit=unit,
        price=Decimal("10.00"),
        is_published=True,
    )
    level = StockService.get_or_create_branch_stock(branch=branch, product=product)
    StockService.increment(
        stock_level_id=level.id,
        quantity=Decimal("20"),
        movement_type=StockMovement.MOVEMENT_ADJUSTMENT,
    )
    StorefrontSettings.objects.get_or_create(
        defaults={"enabled": True, "default_branch": branch, "is_published": True}
    )
    return product, branch


@pytest.mark.django_db
def test_public_catalog_hides_unpublished_products(storefront_catalog):
    product, _branch = storefront_catalog
    client = APIClient()
    response = client.get("/api/v1/ecommerce/storefront/catalog/", HTTP_HOST=HOST)
    assert response.status_code == 200
    names = [item["name"] for item in response.data["data"]["items"]]
    assert "Rice" in names
    product.is_published = False
    product.save(update_fields=["is_published"])
    response = client.get("/api/v1/ecommerce/storefront/catalog/", HTTP_HOST=HOST)
    names = [item["name"] for item in response.data["data"]["items"]]
    assert "Rice" not in names


@pytest.mark.django_db
def test_cod_checkout_decrements_stock(storefront_catalog):
    product, branch = storefront_catalog
    cart, _ = get_or_create_cart(account=None, cart_cookie=None)
    add_item(cart, product=product, quantity=Decimal("2"))
    order, token = place_order(
        cart=cart,
        branch=branch,
        payment_method=EcommerceOrder.PAYMENT_COD,
        email="guest@example.com",
        phone="",
        shipping={"line1": "1 Road", "city": "Dhaka"},
        idempotency_key="idem-1",
    )
    assert order.status == EcommerceOrder.STATUS_CONFIRMED
    assert token
    assert product.stock_levels.first().quantity == Decimal("18")


@pytest.mark.django_db
def test_release_restores_stock_once(storefront_catalog):
    product, branch = storefront_catalog
    cart, _ = get_or_create_cart(account=None, cart_cookie=None)
    add_item(cart, product=product, quantity=Decimal("1"))
    order, _ = place_order(
        cart=cart,
        branch=branch,
        payment_method=EcommerceOrder.PAYMENT_SSLCOMMERZ,
        email="guest@example.com",
        phone="",
        shipping={"line1": "1 Road", "city": "Dhaka"},
        idempotency_key="idem-2",
    )
    release_order_stock(order, note="fail")
    release_order_stock(order, note="fail again")
    assert product.stock_levels.first().quantity == Decimal("20")


@pytest.mark.django_db
def test_sslcommerz_rejects_amount_mismatch(tenant, storefront_catalog):
    product, branch = storefront_catalog
    cart, _ = get_or_create_cart(account=None, cart_cookie=None)
    add_item(cart, product=product, quantity=Decimal("1"))
    order, _ = place_order(
        cart=cart,
        branch=branch,
        payment_method=EcommerceOrder.PAYMENT_SSLCOMMERZ,
        email="guest@example.com",
        phone="",
        shipping={"line1": "1 Road", "city": "Dhaka"},
        idempotency_key="idem-amount",
    )
    tran_id = f"ecom_{tenant.schema_name}_{order.id.hex[:16]}"
    txn = PaymentTransaction.objects.create(
        tran_id=tran_id,
        gateway_slug="sslcommerz",
        amount=order.grand_total,
        currency=order.currency,
        status=PaymentTransaction.STATUS_PENDING,
        source_type="ecommerce_order",
        source_id=order.id,
        is_published=True,
    )
    order.payment_transaction = txn
    order.save(update_fields=["payment_transaction"])
    handle_gateway_callback(
        tran_id=tran_id,
        payload={"amount": "1.00", "currency": order.currency, "val_id": "val-1"},
        outcome="success",
    )
    order.refresh_from_db()
    assert order.status == EcommerceOrder.STATUS_PENDING_PAYMENT


@pytest.mark.django_db
def test_late_payment_marks_unfulfillable(tenant, storefront_catalog):
    product, branch = storefront_catalog
    cart, _ = get_or_create_cart(account=None, cart_cookie=None)
    add_item(cart, product=product, quantity=Decimal("1"))
    order, _ = place_order(
        cart=cart,
        branch=branch,
        payment_method=EcommerceOrder.PAYMENT_SSLCOMMERZ,
        email="guest@example.com",
        phone="",
        shipping={"line1": "1 Road", "city": "Dhaka"},
        idempotency_key="idem-late",
    )
    expire_pending_order(order)
    order.refresh_from_db()
    assert order.status == EcommerceOrder.STATUS_EXPIRED
    tran_id = f"ecom_{tenant.schema_name}_{order.id.hex[:16]}"
    txn = PaymentTransaction.objects.create(
        tran_id=tran_id,
        gateway_slug="sslcommerz",
        amount=order.grand_total,
        currency=order.currency,
        status=PaymentTransaction.STATUS_PENDING,
        source_type="ecommerce_order",
        source_id=order.id,
        is_published=True,
    )
    order.payment_transaction = txn
    order.save(update_fields=["payment_transaction"])
    from unittest.mock import MagicMock, patch

    # Forged callback without server-side validation must never mark order paid
    _, verified_unverified = handle_gateway_callback(
        tran_id=tran_id,
        payload={
            "amount": str(order.grand_total),
            "currency": order.currency,
            "val_id": "val-forged",
        },
        outcome="success",
    )
    assert verified_unverified is False
    order.refresh_from_db()
    assert order.status == EcommerceOrder.STATUS_EXPIRED

    mock_gw = MagicMock()
    mock_gw.validate.return_value = {
        "status": "VALID",
        "tran_id": tran_id,
        "amount": str(order.grand_total),
        "currency": order.currency,
        "val_id": "val-late",
    }
    with (
        patch(
            "apps.ecommerce.services.payments._resolve_tenant_sslcommerz_credentials",
            return_value=({"store_id": "store", "store_password": "pass"}, True),
        ),
        patch(
            "apps.ecommerce.services.payments.get_gateway",
            return_value=mock_gw,
        ),
    ):
        _, verified = handle_gateway_callback(
            tran_id=tran_id,
            payload={
                "amount": str(order.grand_total),
                "currency": order.currency,
                "val_id": "val-late",
            },
            outcome="success",
        )
    assert verified is True
    order.refresh_from_db()
    assert order.status == EcommerceOrder.STATUS_PAID_UNFULFILLABLE
    assert product.stock_levels.first().quantity == Decimal("20")


@pytest.mark.django_db
def test_customer_session_does_not_authenticate_staff(tenant_schema, ecommerce_features):
    client = APIClient()
    response = client.post(
        "/api/v1/ecommerce/storefront/auth/register/",
        {"email": "shopper@example.com", "password": "ShopPass1!", "name": "Shopper"},
        format="json",
        HTTP_HOST=HOST,
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )
    assert response.status_code == 200
    staff = client.get("/api/v1/access/me/", HTTP_HOST=HOST)
    assert staff.status_code in {401, 403}


@pytest.mark.django_db
def test_admin_orders_require_feature(tenant_schema, ecommerce_features, storefront_catalog):
    user = User.objects.create_user(email="staff@example.com", password="TestPass1!")
    role = Role.objects.create(name="Staff", slug="staff-ecom")
    UserRole.objects.create(user_id=user.id, user_email=user.email, role=role)
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get("/api/v1/ecommerce/admin/orders/", HTTP_HOST=HOST)
    assert response.status_code == 403


@pytest.mark.django_db
def test_place_order_is_idempotent(storefront_catalog):
    product, branch = storefront_catalog
    cart, _ = get_or_create_cart(account=None, cart_cookie=None)
    add_item(cart, product=product, quantity=Decimal("1"))
    first, _ = place_order(
        cart=cart,
        branch=branch,
        payment_method=EcommerceOrder.PAYMENT_COD,
        email="guest@example.com",
        phone="",
        shipping={"line1": "1 Road", "city": "Dhaka"},
        idempotency_key="same-key",
    )
    second, _ = place_order(
        cart=cart,
        branch=branch,
        payment_method=EcommerceOrder.PAYMENT_COD,
        email="guest@example.com",
        phone="",
        shipping={"line1": "1 Road", "city": "Dhaka"},
        idempotency_key="same-key",
    )
    assert first.id == second.id
    assert EcommerceOrder.objects.count() == 1
    assert timezone.now()


@pytest.mark.django_db
def test_guest_cart_cookie_roundtrip(storefront_catalog):
    product, _branch = storefront_catalog
    client = APIClient()
    added = client.post(
        "/api/v1/ecommerce/storefront/cart/",
        {"product_id": str(product.id), "quantity": "1"},
        format="json",
        HTTP_HOST=HOST,
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )
    assert added.status_code == 200
    assert added.data["data"]["item_count"] == 1
    assert "cart_token" in added.data["data"]
    listed = client.get(
        "/api/v1/ecommerce/storefront/cart/",
        HTTP_HOST=HOST,
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )
    assert listed.status_code == 200
    assert listed.data["data"]["item_count"] == 1


@pytest.mark.django_db
def test_guest_cart_and_cod_checkout_via_header(storefront_catalog):
    product, _branch = storefront_catalog
    minted = APIClient()
    added = minted.post(
        "/api/v1/ecommerce/storefront/cart/",
        {"product_id": str(product.id), "quantity": "1"},
        format="json",
        HTTP_HOST=HOST,
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )
    assert added.status_code == 200
    token = added.data["data"]["cart_token"]
    fresh = APIClient()
    listed = fresh.get(
        "/api/v1/ecommerce/storefront/cart/",
        HTTP_HOST=HOST,
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        HTTP_X_STORE_CART=token,
    )
    assert listed.status_code == 200
    assert listed.data["data"]["item_count"] == 1
    checkout = fresh.post(
        "/api/v1/ecommerce/storefront/checkout/",
        {
            "payment_method": "cod",
            "email": "guest@example.com",
            "phone": "",
            "shipping": {
                "full_name": "Guest",
                "line1": "1 Road",
                "city": "Dhaka",
                "country": "Bangladesh",
            },
            "idempotency_key": "header-checkout-1",
        },
        format="json",
        HTTP_HOST=HOST,
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        HTTP_X_STORE_CART=token,
    )
    assert checkout.status_code == 200, checkout.data
    assert checkout.data["data"]["status"] == EcommerceOrder.STATUS_CONFIRMED
    assert checkout.data["data"]["guest_token"]


@pytest.mark.django_db
def test_tracking_requires_secret_and_returns_customer_snapshot(storefront_catalog, monkeypatch):
    product, branch = storefront_catalog
    cart, _ = get_or_create_cart(account=None, cart_cookie=None)
    add_item(cart, product=product, quantity=Decimal("2"))
    order, token = place_order(
        cart=cart, branch=branch, payment_method=EcommerceOrder.PAYMENT_COD,
        email="guest@example.com", phone="", shipping={"line1": "1 Road"},
        idempotency_key="tracking-snapshot",
    )
    client = APIClient()
    url = "/api/v1/ecommerce/storefront/order/"
    assert client.get(url, {"id": str(order.id)}, HTTP_HOST=HOST).status_code == 403
    assert client.get(url, {"id": str(order.id), "token": "wrong"}, HTTP_HOST=HOST).status_code == 403
    response = client.get(url, {"id": str(order.id), "token": token}, HTTP_HOST=HOST)
    assert response.status_code == 200
    data = response.data["data"]
    assert data["lines"][0]["name"] == product.name
    assert Decimal(data["lines"][0]["quantity"]) == 2
    assert data["shipping_snapshot"] == {"line1": "1 Road"}
    assert data["events"][-1]["status"] == order.status
    assert "guest_access_hash" not in data
    assert "notes" not in data
    assert client.get(url, {"id": "invalid"}, HTTP_HOST=HOST).status_code == 400

    from apps.ecommerce.views.admin import AdminEcommerceOrderDetailView
    from rest_framework.test import APIRequestFactory

    monkeypatch.setattr(AdminEcommerceOrderDetailView, "get_permissions", lambda self: [])
    update = APIRequestFactory().patch("/", {"status": "fulfilling"}, format="json")
    assert AdminEcommerceOrderDetailView.as_view()(update, order_id=order.id).status_code == 200
    response = client.get(url, {"id": str(order.id), "token": token}, HTTP_HOST=HOST)
    assert response.data["data"]["status"] == "fulfilling"
    assert response.data["data"]["events"][-1]["status"] == "fulfilling"

    from urllib.parse import parse_qs, urlparse
    from apps.ecommerce.services.tracking import has_order_tracking_token, order_tracking_path
    from apps.ecommerce.serializers import AdminOrderSerializer

    shared_query = {key: values[0] for key, values in parse_qs(urlparse(data["tracking_path"]).query).items()}
    anonymous = APIClient()
    shared = anonymous.get(url, shared_query, HTTP_HOST=HOST)
    assert shared.status_code == 200
    assert shared.data["data"]["events"][-1]["status"] == "fulfilling"
    assert shared.data["data"]["tracking_path"] == data["tracking_path"]
    assert AdminOrderSerializer(order).data["tracking_path"] == data["tracking_path"]
    tampered = {**shared_query, "token": shared_query["token"] + "x"}
    assert anonymous.get(url, tampered, HTTP_HOST=HOST).status_code == 403
    with schema_context(get_public_schema_name()):
        assert not has_order_tracking_token(order, shared_query["token"])
    # Account orders have no guest secret but must still support public sharing.
    order.guest_access_hash = ""
    order.save(update_fields=["guest_access_hash"])
    account_query = {key: values[0] for key, values in parse_qs(urlparse(order_tracking_path(order)).query).items()}
    assert anonymous.get(url, account_query, HTTP_HOST=HOST).status_code == 200
    assert anonymous.get(url, shared_query, HTTP_HOST=HOST).status_code == 403
