"""Comprehensive tests for third-party integrations, 5-layer feature gating, and service adapters."""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework.test import APIClient

from apps.access.models import Role, RolePermission, UserRole
from apps.billing.models import Package, PaymentGateway, TenantProductSubscription
from apps.branch.models import Branch
from apps.ecommerce.models import (
    Cart,
    CartItem,
    CourierShipment,
    CustomerAccount,
    EcommerceOrder,
    ManualPaymentSubmission,
    StorefrontSettings,
)
from apps.ecommerce.services.checkout import place_order
from apps.ecommerce.services.payments import initiate_sslcommerz
from apps.integrations.crypto import (
    decrypt_secrets,
    encrypt_secrets,
    mask_secret,
    merge_secret_updates,
)
from apps.integrations.models import PlatformIntegrationConfig, TenantIntegrationConfig
from apps.integrations.registry import (
    PLUGIN_DEFINITIONS,
    SLUG_BKASH_MERCHANT,
    SLUG_BKASH_PERSONAL,
    SLUG_GMAIL_SMTP,
    SLUG_GOOGLE_OAUTH,
    SLUG_PATHAO,
    SLUG_SSLCOMMERZ,
    SLUG_STEADFAST,
)
from apps.integrations.services.bkash_merchant import BkashMerchantService
from apps.integrations.services.bkash_personal import verify_bkash_personal_order
from apps.integrations.services.config_service import (
    save_platform_plugin_config,
    save_tenant_plugin_config,
)
from apps.integrations.services.gating import (
    is_plugin_entitled_for_tenant,
    update_platform_plugin_access,
)
from apps.integrations.services.gmail_smtp import resolve_smtp_for_email_item
from apps.integrations.services.google_oauth import (
    PORTAL_STOREFRONT,
    PORTAL_TENANT_STAFF,
    build_google_authorize_url,
    complete_google_callback,
    consume_google_handoff,
)
from apps.integrations.services.pathao import (
    dispatch_order_via_pathao,
    process_pathao_webhook,
)
from apps.integrations.services.steadfast import (
    dispatch_order_via_steadfast,
    process_steadfast_webhook,
)
from apps.inventory.models import Category, Product, StockLevel, Unit
from apps.tenancy.models import Feature, Tenant, User
from shared.cache.helpers import invalidate_tenant_features


def _make_tenant_admin(tenant, user):
    with schema_context(tenant.schema_name):
        role, _ = Role.objects.get_or_create(
            slug="admin",
            defaults={"name": "Admin", "is_system": True},
        )
        UserRole.objects.get_or_create(user_id=user.id, role=role)


def _setup_seed():
    with schema_context(get_public_schema_name()):
        call_command("sync_features")
        call_command("seed_platform_roles")
        call_command("seed_pos_catalog")


def _subscribe_tenant(tenant, package_slug: str):
    with schema_context(get_public_schema_name()):
        pkg = Package.objects.select_related("software_product").get(slug=package_slug)
        TenantProductSubscription.objects.update_or_create(
            tenant=tenant,
            software_product=pkg.software_product,
            defaults={
                "package": pkg,
                "status": TenantProductSubscription.STATUS_ACTIVE,
                "billing_cycle": "monthly",
            },
        )
        tenant.plan = package_slug
        tenant.features = {}
        tenant.save(update_fields=["plan", "features", "updated_at"])
        invalidate_tenant_features(tenant.id)


# ---------------------------------------------------------------------------
# 1. Encryption & Secret Masking
# ---------------------------------------------------------------------------


def test_fernet_encryption_roundtrip_and_masking():
    raw = {"app_secret": "super-secret-value-9876", "password": "pw"}
    ct = encrypt_secrets(raw)
    assert ct
    assert "super-secret-value-9876" not in ct
    assert decrypt_secrets(ct) == raw
    assert mask_secret("super-secret-value-9876") == "••••••••9876"
    assert mask_secret("pw") == "••••••••"


def test_merge_secret_updates_preserves_existing_on_blank_or_masked():
    existing = {"app_secret": "old-secret-1234", "password": "old-password"}
    merged = merge_secret_updates(
        existing,
        {"app_secret": "", "password": "••••••••word"},
        allowed_keys={"app_secret", "password"},
    )
    assert merged == existing

    merged2 = merge_secret_updates(
        existing,
        {"app_secret": "new-secret-9999"},
        allowed_keys={"app_secret", "password"},
    )
    assert merged2["app_secret"] == "new-secret-9999"
    assert merged2["password"] == "old-password"


# ---------------------------------------------------------------------------
# 2. Strict 4-Layer Hierarchy Enforcement (Platform -> Plan -> Tenant -> Role)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_hierarchy_gating_essential_vs_override_vs_global_disable(
    tenant, tenant_domain, tenant_user
):
    _setup_seed()
    _make_tenant_admin(tenant, tenant_user)
    _subscribe_tenant(tenant, "essential")

    client = APIClient()
    client.force_authenticate(user=tenant_user)
    headers = {"HTTP_HOST": tenant_domain.domain}

    # Essential plan does NOT include integrations -> 403 fail closed
    resp = client.get("/api/v1/integrations/", **headers)
    assert resp.status_code == 403
    resp_detail = client.get(f"/api/v1/integrations/{SLUG_STEADFAST}/", **headers)
    assert resp_detail.status_code == 403

    # Platform Admin enables ONLY steadfast_courier for this specific tenant
    update_platform_plugin_access(
        slug=SLUG_STEADFAST,
        tenant_overrides={str(tenant.id): "enable"},
    )
    resp_list = client.get("/api/v1/integrations/", **headers)
    assert resp_list.status_code == 200
    slugs = [item["slug"] for item in resp_list.data["data"]["items"]]
    assert slugs == [SLUG_STEADFAST]

    # Other plugins remain strictly blocked (403)
    resp_pathao = client.get(f"/api/v1/integrations/{SLUG_PATHAO}/", **headers)
    assert resp_pathao.status_code == 403

    # Platform Admin disables steadfast_courier GLOBALLY -> immediately 403 even with override
    update_platform_plugin_access(slug=SLUG_STEADFAST, global_enabled=False)
    resp_after_global = client.get(f"/api/v1/integrations/{SLUG_STEADFAST}/", **headers)
    assert resp_after_global.status_code == 403

    # Re-enable globally and verify non-admin role levels
    update_platform_plugin_access(slug=SLUG_STEADFAST, global_enabled=True)
    with schema_context(tenant.schema_name):
        staff = User.objects.create_user(
            email="staff@test.com", password="Password123!", full_name="Staff"
        )
        viewer_role = Role.objects.create(name="Viewer", slug="integration_viewer")
        RolePermission.objects.create(
            role=viewer_role, feature_key="integrations", permission_level="view"
        )
        RolePermission.objects.create(
            role=viewer_role,
            feature_key="integration_steadfast",
            permission_level="view",
        )
        UserRole.objects.create(user_id=staff.id, role=viewer_role)

    staff_client = APIClient()
    staff_client.force_authenticate(user=staff)
    assert (
        staff_client.get(f"/api/v1/integrations/{SLUG_STEADFAST}/", **headers).status_code
        == 200
    )
    # View-only role cannot mutate config (403)
    assert (
        staff_client.patch(
            f"/api/v1/integrations/{SLUG_STEADFAST}/",
            {"is_enabled": True},
            format="json",
            **headers,
        ).status_code
        == 403
    )

    # Read-only tenant blocks admin mutations with TENANT_READ_ONLY (403)
    with schema_context(get_public_schema_name()):
        tenant.is_read_only = True
        tenant.save(update_fields=["is_read_only"])
    ro_resp = client.patch(
        f"/api/v1/integrations/{SLUG_STEADFAST}/",
        {"is_enabled": True},
        format="json",
        **headers,
    )
    assert ro_resp.status_code == 403
    with schema_context(get_public_schema_name()):
        tenant.is_read_only = False
        tenant.save(update_fields=["is_read_only"])


@pytest.mark.django_db
def test_platform_integrations_api_governance(tenant):
    _setup_seed()
    with schema_context(get_public_schema_name()):
        superadmin = User.objects.create_superadmin(
            email="boss@platform.test", password="SuperPassword123!"
        )
    client = APIClient()
    client.force_authenticate(user=superadmin)

    res = client.get("/api/v1/platform-owner/integrations/")
    assert res.status_code == 200
    assert len(res.data["data"]["items"]) == len(PLUGIN_DEFINITIONS)

    # Save encrypted platform Google OAuth credentials
    save_res = client.patch(
        f"/api/v1/platform-owner/integrations/{SLUG_GOOGLE_OAUTH}/config/",
        {
            "is_enabled": True,
            "public_config": {
                "client_id": "12345.apps.googleusercontent.com",
                "allow_platform_login": True,
            },
            "secrets": {"client_secret": "GOCSPX-topsecretvalue99"},
        },
        format="json",
    )
    assert save_res.status_code == 200
    # Plaintext secret must NEVER leak in API response
    assert "GOCSPX-topsecretvalue99" not in str(save_res.data)
    assert save_res.data["data"]["masked_secrets"]["client_secret"] == "••••••••ue99"

    # Public auth provider probe reflects platform Google login
    prov = APIClient().get("/api/v1/platform-owner/auth/providers/")
    assert prov.status_code == 200
    assert prov.data["data"]["google_oauth_enabled"] is True


# ---------------------------------------------------------------------------
# 3. SSLCommerz Strictly Tenant-Owned (No Platform Fallback!)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_sslcommerz_never_falls_back_to_platform_credentials(tenant, tenant_domain):
    _setup_seed()
    _subscribe_tenant(tenant, "advance")
    with schema_context(get_public_schema_name()):
        PaymentGateway.objects.filter(slug="sslcommerz").update(
            platform_credentials={
                "store_id": "platform_store",
                "store_password": "platform_secret",
            }
        )
    with schema_context(tenant.schema_name):
        branch = Branch.objects.create(name="Main", code="MAIN")
        order = EcommerceOrder.objects.create(
            order_number="EC-NOFALLBACK",
            idempotency_key="idem-nofb-1",
            branch=branch,
            status=EcommerceOrder.STATUS_PENDING_PAYMENT,
            payment_method=EcommerceOrder.PAYMENT_SSLCOMMERZ,
            grand_total=Decimal("100.00"),
            email="shopper@test.com",
        )
        with pytest.raises(ValueError, match="not configured"):
            initiate_sslcommerz(request=None, order=order, tenant=tenant)


# ---------------------------------------------------------------------------
# 4. bKash Personal Manual Checkout & Admin Approve/Reject Workflow
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_bkash_personal_checkout_and_admin_verification(
    tenant, tenant_domain, tenant_user
):
    _setup_seed()
    _subscribe_tenant(tenant, "advance")
    _make_tenant_admin(tenant, tenant_user)

    with schema_context(tenant.schema_name):
        save_tenant_plugin_config(
            tenant=tenant,
            slug=SLUG_BKASH_PERSONAL,
            data={
                "is_enabled": True,
                "public_config": {
                    "phone_number": "01711223344",
                    "account_type": "personal",
                    "extra_charge_percent": "2.00",
                    "instructions": "Send money and enter TrxID",
                },
            },
        )
        branch = Branch.objects.create(name="Main", code="MAIN")
        StorefrontSettings.objects.create(enabled=True, default_branch=branch)
        cat = Category.objects.create(name="Groceries", slug="groceries")
        unit = Unit.objects.create(name="Bag", short_name="bag")
        prod = Product.objects.create(
            name="Rice 5kg",
            slug="rice-5kg",
            sku="RICE-5",
            category=cat,
            unit=unit,
            price=Decimal("500.00"),
            is_published=True,
        )
        StockLevel.objects.create(
            location_type=StockLevel.LOCATION_BRANCH,
            branch=branch,
            product=prod,
            quantity=Decimal("10"),
        )
        cart = Cart.objects.create(kind=Cart.KIND_GUEST)
        CartItem.objects.create(cart=cart, product=prod, quantity=Decimal("1"))

        order, _ = place_order(
            cart=cart,
            branch=branch,
            payment_method=EcommerceOrder.PAYMENT_BKASH_PERSONAL,
            email="buyer@test.com",
            phone="01811223344",
            shipping={"full_name": "Buyer", "line1": "House 1", "city": "Dhaka"},
            idempotency_key="bkash-p-idem-1",
            tenant=tenant,
            bkash_sender_number="01811223344",
            bkash_trx_id="TRX99887766",
        )
        assert order.status == EcommerceOrder.STATUS_PENDING_VERIFICATION
        assert order.expires_at is None  # Exempt from 30-min auto-expiry
        assert order.extra_fee_total == Decimal("10.00")  # 2% of 500
        assert order.grand_total == Decimal("510.00")

        sub = ManualPaymentSubmission.objects.get(order=order)
        assert sub.trx_id == "TRX99887766"
        assert sub.status == ManualPaymentSubmission.STATUS_PENDING

        # Admin approves payment -> order becomes confirmed
        approved = verify_bkash_personal_order(
            order=order, action="approve", actor=tenant_user, note="Verified in app"
        )
        assert approved.status == EcommerceOrder.STATUS_CONFIRMED
        sub.refresh_from_db()
        assert sub.status == ManualPaymentSubmission.STATUS_APPROVED


# ---------------------------------------------------------------------------
# 5. Gmail SMTP Resolution Priority (Tenant -> Platform -> Default)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_gmail_smtp_resolution_priority(tenant):
    _setup_seed()
    _subscribe_tenant(tenant, "essential")

    # Configure platform Gmail SMTP
    save_platform_plugin_config(
        slug=SLUG_GMAIL_SMTP,
        data={
            "is_enabled": True,
            "public_config": {
                "email": "platform@gmail.com",
                "from_name": "SuperMart Platform",
            },
            "secrets": {"app_password": "abcd efgh ijkl mnop"},
        },
    )

    # Tenant not entitled -> falls back to Platform Gmail SMTP
    conn, from_addr, _ = resolve_smtp_for_email_item(tenant)
    assert conn is not None
    assert "platform@gmail.com" in from_addr

    # Enable Gmail SMTP for tenant & configure tenant Gmail -> uses Tenant Gmail!
    update_platform_plugin_access(
        slug=SLUG_GMAIL_SMTP, tenant_overrides={str(tenant.id): "enable"}
    )
    with schema_context(get_public_schema_name()):
        tenant.refresh_from_db()
    with schema_context(tenant.schema_name):
        save_tenant_plugin_config(
            tenant=tenant,
            slug=SLUG_GMAIL_SMTP,
            data={
                "is_enabled": True,
                "public_config": {
                    "email": "store@gmail.com",
                    "from_name": "Demo Store",
                },
                "secrets": {"app_password": "zzzz yyyy xxxx wwww"},
            },
        )
    conn2, from_addr2, _ = resolve_smtp_for_email_item(tenant)
    assert conn2 is not None
    assert "store@gmail.com" in from_addr2
    assert "Demo Store" in from_addr2


# ---------------------------------------------------------------------------
# 6. Google OAuth Flow (Storefront Create + Tenant Staff Strict Match)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_google_oauth_storefront_and_staff_strict_match(tenant, tenant_domain, tenant_user):
    _setup_seed()
    _subscribe_tenant(tenant, "advance")

    save_platform_plugin_config(
        slug=SLUG_GOOGLE_OAUTH,
        data={
            "is_enabled": True,
            "public_config": {"client_id": "test-client.apps.googleusercontent.com"},
            "secrets": {"client_secret": "GOCSPX-secret"},
        },
    )
    with schema_context(tenant.schema_name):
        save_tenant_plugin_config(
            tenant=tenant,
            slug=SLUG_GOOGLE_OAUTH,
            data={
                "is_enabled": True,
                "public_config": {
                    "use_platform_credentials": True,
                    "allow_storefront_login": True,
                    "allow_staff_login": True,
                },
            },
        )

    from rest_framework.test import APIRequestFactory

    factory = APIRequestFactory()
    req = factory.get("/api/v1/integrations/google/start/", HTTP_HOST=tenant_domain.domain)

    # 1. Storefront customer auto-creates CustomerAccount
    auth_url = build_google_authorize_url(
        request=req, portal=PORTAL_STOREFRONT, tenant=tenant
    )
    assert "accounts.google.com/o/oauth2/v2/auth" in auth_url
    state = auth_url.split("state=")[1].split("&")[0]

    with patch(
        "apps.integrations.services.google_oauth.http_request_json",
        side_effect=[
            (200, {"access_token": "ya29.mock"}),
            (
                200,
                {
                    "sub": "google-sub-shopper-1",
                    "email": "newshopper@gmail.com",
                    "email_verified": True,
                    "name": "New Shopper",
                },
            ),
        ],
    ):
        cb = complete_google_callback(code="auth-code-1", state=state)
        assert "source=google" in cb["redirect_url"]
        handoff = consume_google_handoff(cb["handoff_code"])
        assert handoff is not None and handoff["portal"] == PORTAL_STOREFRONT

    with schema_context(tenant.schema_name):
        assert CustomerAccount.objects.filter(
            email="newshopper@gmail.com", google_sub="google-sub-shopper-1"
        ).exists()

    # 2. Tenant staff rejects unknown Google email (never auto-creates staff!)
    staff_url = build_google_authorize_url(
        request=req, portal=PORTAL_TENANT_STAFF, tenant=tenant
    )
    staff_state = staff_url.split("state=")[1].split("&")[0]
    with patch(
        "apps.integrations.services.google_oauth.http_request_json",
        side_effect=[
            (200, {"access_token": "ya29.mock"}),
            (
                200,
                {
                    "sub": "google-sub-stranger",
                    "email": "stranger@gmail.com",
                    "email_verified": True,
                    "name": "Stranger",
                },
            ),
        ],
    ):
        with pytest.raises(ValueError, match="No active staff account"):
            complete_google_callback(code="auth-code-2", state=staff_state)


# ---------------------------------------------------------------------------
# 7. bKash Merchant, SteadFast & Pathao Courier Adapters (Mocked HTTP + Webhooks)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_bkash_merchant_and_couriers_dispatch_and_webhooks(tenant):
    _setup_seed()
    _subscribe_tenant(tenant, "advance")

    # bKash Merchant token grant + create payment
    svc = BkashMerchantService(
        app_key="key123",
        app_secret="sec123",
        username="user",
        password="pw",
        is_sandbox=True,
    )
    with patch(
        "apps.integrations.services.bkash_merchant.http_request_json",
        side_effect=[
            (200, {"id_token": "tok_abc", "statusCode": "0000"}),
            (
                200,
                {
                    "paymentID": "PAY123",
                    "bkashURL": "https://sandbox.bkash.com/pay/PAY123",
                    "statusCode": "0000",
                },
            ),
        ],
    ):
        created = svc.create_payment(
            amount=Decimal("250.00"),
            merchant_invoice_number="EC-1234",
            callback_url="https://demo.localhost/cb",
        )
        assert created["payment_id"] == "PAY123"
        assert "bkash.com" in created["gateway_url"]

    # SteadFast & Pathao dispatch + webhook sync
    with schema_context(tenant.schema_name):
        sf_cfg = save_tenant_plugin_config(
            tenant=tenant,
            slug=SLUG_STEADFAST,
            data={
                "is_enabled": True,
                "public_config": {"api_key": "sf-api-key"},
                "secrets": {"secret_key": "sf-sec-key", "webhook_token": "sf-wh-tok"},
            },
        )
        assert sf_cfg.is_enabled
        save_tenant_plugin_config(
            tenant=tenant,
            slug=SLUG_PATHAO,
            data={
                "is_enabled": True,
                "is_sandbox": True,
                "public_config": {
                    "client_id": "p-cid",
                    "username": "p-user",
                    "store_id": "101",
                },
                "secrets": {
                    "client_secret": "p-sec",
                    "password": "p-pw",
                    "webhook_secret": "p-wh-sec",
                },
            },
        )

        branch = Branch.objects.create(name="Main", code="MAIN")
        order = EcommerceOrder.objects.create(
            order_number="EC-COURIER-1",
            idempotency_key="idem-courier-1",
            branch=branch,
            status=EcommerceOrder.STATUS_CONFIRMED,
            payment_method=EcommerceOrder.PAYMENT_COD,
            grand_total=Decimal("800.00"),
            email="cust@test.com",
            phone="01700001111",
            shipping_snapshot={"full_name": "Ali", "line1": "Road 10", "city": "Dhaka"},
        )

        with patch(
            "apps.integrations.services.steadfast.http_request_json",
            return_value=(
                200,
                {
                    "status": 200,
                    "consignment": {
                        "consignment_id": 554433,
                        "tracking_code": "SF-TRK-554433",
                        "status": "in_review",
                    },
                },
            ),
        ):
            sf_ship = dispatch_order_via_steadfast(tenant=tenant, order=order)
            assert sf_ship.consignment_id == "554433"
            assert sf_ship.tracking_code == "SF-TRK-554433"

        with patch(
            "apps.integrations.services.pathao.http_request_json",
            side_effect=[
                (200, {"access_token": "pathao-tok", "expires_in": 3600}),
                (
                    200,
                    {
                        "data": {
                            "consignment_id": "PA-9988",
                            "merchant_order_id": "EC-COURIER-1",
                            "order_status": "Pending",
                            "delivery_fee": 60,
                        }
                    },
                ),
            ],
        ):
            pa_ship = dispatch_order_via_pathao(
                tenant=tenant,
                order=order,
                recipient_city=1,
                recipient_zone=2,
            )
            assert pa_ship.consignment_id == "PA-9988"
            assert pa_ship.delivery_fee == Decimal("60.00")

    # SteadFast webhook rejects bad token & updates on valid token
    assert (
        process_steadfast_webhook(
            tenant=tenant,
            token="wrong-token",
            payload={"consignment_id": "554433", "status": "delivered"},
        )
        is False
    )
    assert (
        process_steadfast_webhook(
            tenant=tenant,
            token="sf-wh-tok",
            payload={"consignment_id": "554433", "status": "delivered"},
        )
        is True
    )
    with schema_context(tenant.schema_name):
        sf_ship.refresh_from_db()
        assert sf_ship.status == "delivered"

    # Pathao webhook integration handshake + event update
    ok_hs, secret_hdr = process_pathao_webhook(
        tenant=tenant,
        signature="p-wh-sec",
        raw_body=b'{"event":"webhook_integration"}',
        payload={"event": "webhook_integration"},
    )
    assert ok_hs is True and secret_hdr == "p-wh-sec"
    ok_ev, _ = process_pathao_webhook(
        tenant=tenant,
        signature="p-wh-sec",
        raw_body=b'{"consignment_id":"PA-9988","order_status":"Delivered"}',
        payload={"consignment_id": "PA-9988", "order_status": "Delivered"},
    )
    assert ok_ev is True
    with schema_context(tenant.schema_name):
        pa_ship.refresh_from_db()
        assert pa_ship.status == "Delivered"


# ---------------------------------------------------------------------------
# 8. SteadFast Customer Fraud / Delivery History Check API
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_steadfast_fraud_check_risk_scoring_gating_and_caching(
    tenant, tenant_domain, tenant_user
):
    _setup_seed()
    _make_tenant_admin(tenant, tenant_user)
    _subscribe_tenant(tenant, "essential")

    client = APIClient()
    client.force_authenticate(user=tenant_user)
    headers = {"HTTP_HOST": tenant_domain.domain}

    # Strictly blocked when SteadFast is not enabled for tenant
    blocked = client.get(
        "/api/v1/integrations/steadfast/fraud-check/?phone=01712345678", **headers
    )
    assert blocked.status_code == 403

    # Enable SteadFast for tenant and save credentials
    update_platform_plugin_access(
        slug=SLUG_STEADFAST, tenant_overrides={str(tenant.id): "enable"}
    )
    with schema_context(tenant.schema_name):
        save_tenant_plugin_config(
            tenant=tenant,
            slug=SLUG_STEADFAST,
            data={
                "is_enabled": True,
                "public_config": {"api_key": "sf-key"},
                "secrets": {"secret_key": "sf-sec"},
            },
        )
        branch = Branch.objects.create(name="Main", code="MAIN")
        EcommerceOrder.objects.create(
            order_number="EC-LOCAL-1",
            idempotency_key="idem-local-1",
            branch=branch,
            status=EcommerceOrder.STATUS_CANCELLED,
            payment_method=EcommerceOrder.PAYMENT_COD,
            grand_total=Decimal("450.00"),
            email="risk@test.com",
            phone="+8801712345678",
        )

    # High-risk customer (7 delivered, 10 cancelled -> 41.2% success + fraud report)
    with patch(
        "apps.integrations.services.steadfast.http_request_json",
        return_value=(
            200,
            {
                "Total_parcels": 17,
                "total_delivered": 7,
                "total_cancelled": 10,
                "total_fraud_reports": [{"name": "Shop X", "details": "Refused COD"}],
            },
        ),
    ) as mock_http:
        res = client.get(
            "/api/v1/integrations/steadfast/fraud-check/?phone=%2B88017-1234-5678",
            **headers,
        )
        assert res.status_code == 200
        data = res.data["data"]
        assert data["phone"] == "01712345678"
        assert data["total_parcels"] == 17
        assert data["total_delivered"] == 7
        assert data["total_cancelled"] == 10
        assert data["success_ratio"] == 41.2
        assert data["risk_level"] == "high"
        assert data["fraud_report_count"] == 1
        assert data["local_history"]["total_orders"] == 1
        assert data["local_history"]["cancelled_orders"] == 1
        assert data["cached"] is False
        assert mock_http.call_count == 1

        # Second call served from Redis cache (no duplicate upstream hit)
        res_cached = client.get(
            "/api/v1/integrations/steadfast/fraud-check/?phone=01712345678", **headers
        )
        assert res_cached.status_code == 200
        assert res_cached.data["data"]["cached"] is True
        assert mock_http.call_count == 1

        # Force refresh bypasses cache
        res_refresh = client.get(
            "/api/v1/integrations/steadfast/fraud-check/?phone=01712345678&refresh=1",
            **headers,
        )
        assert res_refresh.status_code == 200
        assert res_refresh.data["data"]["cached"] is False
        assert mock_http.call_count == 2

    # Trusted customer (19 delivered, 1 cancelled -> 95% success)
    with patch(
        "apps.integrations.services.steadfast.http_request_json",
        return_value=(
            200,
            {
                "total_parcels": 20,
                "total_delivered": 19,
                "total_cancelled": 1,
                "total_fraud_reports": [],
            },
        ),
    ):
        res_trusted = client.get(
            "/api/v1/integrations/steadfast/fraud-check/?phone=01812345678", **headers
        )
        assert res_trusted.status_code == 200
        assert res_trusted.data["data"]["risk_level"] == "low"
        assert res_trusted.data["data"]["success_ratio"] == 95.0


# ---------------------------------------------------------------------------
# 10. Stripe Integration + All 4 Gateways for SaaS Subscriptions & Storefront
# ---------------------------------------------------------------------------


def test_stripe_service_validation_and_webhook_signature():
    import hashlib
    import hmac
    import time

    from apps.integrations.services.stripe_service import (
        StripeService,
        from_stripe_minor_units,
        to_stripe_minor_units,
        verify_stripe_webhook_signature,
    )

    assert to_stripe_minor_units(Decimal("29.99"), "USD") == 2999
    assert to_stripe_minor_units(Decimal("1500"), "JPY") == 1500
    assert from_stripe_minor_units(2999, "USD") == Decimal("29.99")
    assert from_stripe_minor_units(1500, "JPY") == Decimal("1500.00")

    # Reject live key when sandbox=True
    svc_mismatch = StripeService(
        publishable_key="pk_live_123",
        secret_key="sk_live_123",
        is_sandbox=True,
    )
    with pytest.raises(ValueError, match="Sandbox Mode"):
        svc_mismatch.test_connection()

    svc = StripeService(
        publishable_key="pk_test_abc",
        secret_key="sk_test_abc",
        webhook_secret="whsec_test_secret",
        is_sandbox=True,
        success_url="http://localhost:8002/cb?outcome=success",
        cancel_url="http://localhost:8002/cb?outcome=cancel",
    )
    with patch(
        "apps.integrations.services.stripe_service.http_request_json",
        return_value=(200, {"livemode": False, "available": [{"currency": "usd", "amount": 4250}]}),
    ):
        res = svc.test_connection()
        assert res["ok"] is True
        assert "42.50 USD" in res["balance"]

    # Webhook signature verification
    raw = b'{"id":"evt_1","type":"checkout.session.completed"}'
    ts = str(int(time.time()))
    sig = hmac.new(
        b"whsec_test_secret", f"{ts}.".encode("utf-8") + raw, hashlib.sha256
    ).hexdigest()
    assert verify_stripe_webhook_signature(
        raw_body=raw,
        sig_header=f"t={ts},v1={sig}",
        webhook_secret="whsec_test_secret",
    )
    assert not verify_stripe_webhook_signature(
        raw_body=raw,
        sig_header=f"t={ts},v1=deadbeef",
        webhook_secret="whsec_test_secret",
    )


@pytest.mark.django_db
def test_platform_saas_subscription_all_four_gateways(tenant, tenant_domain):
    import hashlib
    import hmac
    import json
    import time
    from rest_framework.test import APIRequestFactory

    from apps.billing.models import TenantProductSubscription, TenantSubscriptionInvoice
    from apps.billing.serializers.subscription import PlatformSubscriptionInvoiceUpdateSerializer
    from apps.billing.services.subscription_billing import (
        initiate_for_tenant,
        list_platform_subscription_payment_methods,
    )
    from apps.integrations.registry import SLUG_STRIPE

    _setup_seed()
    _subscribe_tenant(tenant, "essential")

    # Configure ALL 4 Platform payment gateways for SaaS subscription billing
    save_platform_plugin_config(
        slug=SLUG_STRIPE,
        data={
            "is_enabled": True,
            "is_sandbox": True,
            "public_config": {
                "publishable_key": "pk_test_platform",
                "is_enabled_for_subscriptions": True,
            },
            "secrets": {
                "secret_key": "sk_test_platform",
                "webhook_secret": "whsec_platform_123",
            },
        },
    )
    save_platform_plugin_config(
        slug=SLUG_SSLCOMMERZ,
        data={
            "is_enabled": True,
            "is_sandbox": True,
            "public_config": {
                "store_id": "platform_store",
                "is_enabled_for_subscriptions": True,
            },
            "secrets": {"store_password": "platform_store_pw"},
        },
    )
    save_platform_plugin_config(
        slug=SLUG_BKASH_MERCHANT,
        data={
            "is_enabled": True,
            "is_sandbox": True,
            "public_config": {
                "app_key": "bk_key",
                "username": "bk_user",
                "is_enabled_for_subscriptions": True,
            },
            "secrets": {"app_secret": "bk_sec", "password": "bk_pw"},
        },
    )
    save_platform_plugin_config(
        slug=SLUG_BKASH_PERSONAL,
        data={
            "is_enabled": True,
            "public_config": {
                "phone_number": "01711223344",
                "account_type": "personal",
                "extra_charge_percent": "1.50",
                "instructions": "Send money and enter TrxID",
                "is_enabled_for_subscriptions": True,
            },
        },
    )

    methods = list_platform_subscription_payment_methods()
    method_ids = [m["id"] for m in methods]
    assert method_ids == ["stripe", "sslcommerz", "bkash_merchant", "bkash_personal"]

    factory = APIRequestFactory()
    req = factory.post("/api/v1/billing/subscription/initiate-change/", HTTP_HOST=tenant_domain.domain)

    # 1. Initiate via Stripe + finalize via signed Platform webhook
    with patch(
        "apps.integrations.services.stripe_service.http_request_json",
        return_value=(
            200,
            {"id": "cs_test_sub_1", "url": "https://checkout.stripe.com/c/pay/cs_test_sub_1"},
        ),
    ):
        gw_url, tran_id, inv = initiate_for_tenant(
            tenant=tenant,
            package_slug="advance",
            billing_cycle="monthly",
            request=req,
            gateway_slug="stripe",
        )
    assert gw_url == "https://checkout.stripe.com/c/pay/cs_test_sub_1"
    assert inv.gateway_slug == "stripe"
    assert inv.status == TenantSubscriptionInvoice.STATUS_PENDING

    client = APIClient()
    wh_payload = json.dumps(
        {
            "id": "evt_sub_1",
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": "cs_test_sub_1",
                    "client_reference_id": tran_id,
                    "payment_status": "paid",
                    "payment_intent": "pi_test_sub_1",
                    "currency": inv.currency.lower(),
                    "amount_total": int(inv.amount * 100),
                    "metadata": {"tran_id": tran_id, "scope": "subscription"},
                }
            },
        }
    ).encode("utf-8")
    ts = str(int(time.time()))
    sig = hmac.new(
        b"whsec_platform_123", f"{ts}.".encode("utf-8") + wh_payload, hashlib.sha256
    ).hexdigest()
    wh_res = client.post(
        "/api/v1/integrations/webhooks/stripe/platform/",
        data=wh_payload,
        content_type="application/json",
        HTTP_STRIPE_SIGNATURE=f"t={ts},v1={sig}",
    )
    assert wh_res.status_code == 200
    with schema_context(get_public_schema_name()):
        inv.refresh_from_db()
        assert inv.status == TenantSubscriptionInvoice.STATUS_SUCCESS
        sub = TenantProductSubscription.objects.filter(tenant=tenant, status="active").first()
        assert sub is not None
        assert sub.package.slug == "advance"

    # 2. Initiate via Platform bKash Personal + Platform Admin approval
    gw_url2, tran_id2, inv2 = initiate_for_tenant(
        tenant=tenant,
        package_slug="essential",
        billing_cycle="monthly",
        request=req,
        gateway_slug="bkash_personal",
        bkash_sender_number="01899887766",
        bkash_trx_id="SUBTRX12345",
    )
    assert gw_url2 == ""
    assert inv2.gateway_slug == "bkash_personal"
    assert inv2.status == TenantSubscriptionInvoice.STATUS_PENDING
    assert inv2.gateway_response["manual_payment"]["trx_id"] == "SUBTRX12345"

    with schema_context(get_public_schema_name()):
        ser = PlatformSubscriptionInvoiceUpdateSerializer(
            inv2, data={"status": TenantSubscriptionInvoice.STATUS_SUCCESS}, partial=True
        )
        assert ser.is_valid(), ser.errors
        ser.save()
        inv2.refresh_from_db()
        assert inv2.status == TenantSubscriptionInvoice.STATUS_SUCCESS


@pytest.mark.django_db
def test_storefront_stripe_checkout_and_signed_webhook(tenant, tenant_domain):
    import hashlib
    import hmac
    import json
    import time
    from rest_framework.test import APIRequestFactory

    from apps.billing.models import PaymentTransaction
    from apps.ecommerce.services.payments import initiate_stripe
    from apps.integrations.registry import SLUG_STRIPE

    _setup_seed()
    _subscribe_tenant(tenant, "essential")

    # Before enabling Stripe, tenant storefront cannot use Stripe
    with schema_context(tenant.schema_name):
        branch = Branch.objects.create(name="Main", code="MAIN")
        StorefrontSettings.objects.update_or_create(
            defaults={"enabled": True, "cod_enabled": True, "default_branch": branch}
        )
        cat = Category.objects.create(name="Beverages", slug="beverages")
        unit = Unit.objects.create(name="Piece", short_name="pc")
        prod = Product.objects.create(
            name="Coffee Beans",
            sku="COFFEE-1",
            slug="coffee-beans",
            category=cat,
            unit=unit,
            price=Decimal("25.00"),
            cost=Decimal("10.00"),
            is_active=True,
            is_published=True,
        )
        StockLevel.objects.create(
            location_type=StockLevel.LOCATION_BRANCH,
            branch=branch,
            product=prod,
            quantity=Decimal("10"),
        )
        cart = Cart.objects.create(kind=Cart.KIND_GUEST)
        CartItem.objects.create(cart=cart, product=prod, quantity=Decimal("2"))

        with pytest.raises(Exception):
            place_order(
                cart=cart,
                branch=branch,
                payment_method=EcommerceOrder.PAYMENT_STRIPE,
                email="shopper@test.com",
                phone="01700000001",
                shipping={"full_name": "Shopper", "line1": "123 St", "city": "Dhaka"},
                idempotency_key="stripe-order-blocked",
                tenant=tenant,
            )

    # Platform enables Stripe for tenant + tenant saves its own Stripe credentials
    update_platform_plugin_access(
        slug=SLUG_STRIPE, tenant_overrides={str(tenant.id): "enable"}
    )
    with schema_context(get_public_schema_name()):
        tenant.refresh_from_db()
    with schema_context(tenant.schema_name):
        save_tenant_plugin_config(
            tenant=tenant,
            slug=SLUG_STRIPE,
            data={
                "is_enabled": True,
                "is_sandbox": True,
                "public_config": {"publishable_key": "pk_test_tenant_shop"},
                "secrets": {
                    "secret_key": "sk_test_tenant_shop",
                    "webhook_secret": "whsec_tenant_shop",
                },
            },
        )
        order, _ = place_order(
            cart=cart,
            branch=branch,
            payment_method=EcommerceOrder.PAYMENT_STRIPE,
            email="shopper@test.com",
            phone="01700000001",
            shipping={"full_name": "Shopper", "line1": "123 St", "city": "Dhaka"},
            idempotency_key="stripe-order-ok",
            tenant=tenant,
        )
        assert order.status == EcommerceOrder.STATUS_PENDING_PAYMENT
        assert order.payment_method == EcommerceOrder.PAYMENT_STRIPE

        factory = APIRequestFactory()
        req = factory.post("/api/v1/ecommerce/storefront/checkout/", HTTP_HOST=tenant_domain.domain)
        with patch(
            "apps.integrations.services.stripe_service.http_request_json",
            return_value=(
                200,
                {"id": "cs_test_sf_1", "url": "https://checkout.stripe.com/c/pay/cs_test_sf_1"},
            ),
        ):
            init = initiate_stripe(request=req, order=order, tenant=tenant)
        assert init["gateway_url"] == "https://checkout.stripe.com/c/pay/cs_test_sf_1"
        tran_id = init["tran_id"]
        grand_total = order.grand_total
        currency = order.currency

    # Deliver signed tenant Stripe webhook -> confirms order!
    client = APIClient()
    wh_payload = json.dumps(
        {
            "id": "evt_sf_1",
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": "cs_test_sf_1",
                    "client_reference_id": tran_id,
                    "payment_status": "paid",
                    "payment_intent": "pi_sf_1",
                    "currency": currency.lower(),
                    "amount_total": int(grand_total * 100),
                    "metadata": {"tran_id": tran_id, "scope": "storefront"},
                }
            },
        }
    ).encode("utf-8")
    ts = str(int(time.time()))
    sig = hmac.new(
        b"whsec_tenant_shop", f"{ts}.".encode("utf-8") + wh_payload, hashlib.sha256
    ).hexdigest()
    res = client.post(
        f"/api/v1/integrations/webhooks/stripe/{tenant.slug}/",
        data=wh_payload,
        content_type="application/json",
        HTTP_STRIPE_SIGNATURE=f"t={ts},v1={sig}",
    )
    assert res.status_code == 200
    with schema_context(tenant.schema_name):
        order.refresh_from_db()
        assert order.status == EcommerceOrder.STATUS_CONFIRMED
        txn = PaymentTransaction.objects.get(tran_id=tran_id)
        assert txn.status == PaymentTransaction.STATUS_SUCCESS
        assert txn.val_id == "pi_sf_1"
