"""Comprehensive tests for Meta Social, Messaging & OAuth Suite."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import urllib.parse
import uuid
from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.test import RequestFactory
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework.test import APIClient

from apps.access.models import Role, RolePermission, UserRole
from apps.billing.models import Package, TenantProductSubscription
from apps.ecommerce.models import CustomerAccount, StorefrontSettings
from apps.integrations.models import (
    MetaAutoReplyRule,
    MetaChannelRoute,
    MetaConversationThread,
    MetaMessage,
    MetaSocialPost,
    WhatsAppBroadcastCampaign,
    WhatsAppTemplate,
)
from apps.integrations.registry import (
    SLUG_FACEBOOK_PAGE,
    SLUG_INSTAGRAM,
    SLUG_META_OAUTH,
    SLUG_META_SUITE,
    SLUG_THREADS,
    SLUG_WHATSAPP,
)
from apps.integrations.services.config_service import (
    save_platform_plugin_config,
    save_tenant_plugin_config,
)
from apps.integrations.services.gating import (
    is_plugin_entitled_for_tenant,
    resolve_meta_app_credentials,
    update_platform_plugin_access,
)
from apps.integrations.services.meta.client import register_meta_channel_route
from apps.integrations.services.meta.facebook import connect_facebook_page
from apps.integrations.services.meta.inbox_and_webhooks import (
    process_meta_webhook_payload,
)
from apps.integrations.services.meta.instagram import connect_instagram_account
from apps.integrations.services.meta.threads import connect_threads_account
from apps.integrations.services.meta.whatsapp import (
    connect_whatsapp_account,
    send_whatsapp_order_alert,
)
from apps.integrations.services.meta_oauth import (
    PORTAL_PLATFORM,
    PORTAL_STOREFRONT,
    PORTAL_TENANT_STAFF,
    build_meta_login_authorize_url,
    complete_meta_login_callback,
    consume_meta_handoff,
    is_meta_login_available,
)
from apps.integrations.tasks import dispatch_due_meta_scheduled_posts
from apps.inventory.models import Category, Product, Unit
from apps.tenancy.models import Domain, Feature, Tenant, User
from shared.cache.helpers import invalidate_tenant_features


def _setup_seed():
    with schema_context(get_public_schema_name()):
        call_command("sync_features")
        call_command("seed_platform_roles")
        call_command("seed_pos_catalog")


def _make_tenant_admin(tenant, user):
    with schema_context(tenant.schema_name):
        role, _ = Role.objects.get_or_create(
            slug="admin",
            defaults={"name": "Admin", "is_system": True},
        )
        UserRole.objects.get_or_create(user_id=user.id, role=role)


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


def _configure_platform_meta_app(
    *,
    app_id: str = "meta-app-123",
    app_secret: str = "meta-secret-xyz",
    verify_token: str = "verify-token-abc",
    threads_app_id: str = "threads-app-999",
    threads_app_secret: str = "threads-secret-999",
):
    save_platform_plugin_config(
        slug=SLUG_META_SUITE,
        data={
            "is_enabled": True,
            "public_config": {
                "app_id": app_id,
                "graph_api_version": "v21.0",
                "threads_app_id": threads_app_id,
                "whatsapp_config_id": "wa-cfg-1",
            },
            "secrets": {
                "app_secret": app_secret,
                "webhook_verify_token": verify_token,
                "threads_app_secret": threads_app_secret,
            },
        },
    )


def _sign_hub_body(body_bytes: bytes, secret: str) -> str:
    digest = hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


# ---------------------------------------------------------------------------
# 1. Hierarchical Gating & Shared Credential Inheritance
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_meta_hierarchical_gating_and_independent_meta_oauth(
    tenant, tenant_domain, tenant_user
):
    _setup_seed()
    _make_tenant_admin(tenant, tenant_user)
    _subscribe_tenant(tenant, "enterprise")

    # Enterprise includes all 6 Meta keys initially
    for slug in (
        SLUG_META_OAUTH,
        SLUG_META_SUITE,
        SLUG_FACEBOOK_PAGE,
        SLUG_INSTAGRAM,
        SLUG_THREADS,
        SLUG_WHATSAPP,
    ):
        assert is_plugin_entitled_for_tenant(tenant, slug) is True

    # Disable parent `meta_suite` globally (without cascading) -> blocks all 4 social children
    # BUT leaves independent `meta_oauth` enabled!
    update_platform_plugin_access(
        slug=SLUG_META_SUITE, global_enabled=False, cascade_children=False
    )
    invalidate_tenant_features(tenant.id)

    assert is_plugin_entitled_for_tenant(tenant, SLUG_META_SUITE) is False
    assert is_plugin_entitled_for_tenant(tenant, SLUG_FACEBOOK_PAGE) is False
    assert is_plugin_entitled_for_tenant(tenant, SLUG_INSTAGRAM) is False
    assert is_plugin_entitled_for_tenant(tenant, SLUG_THREADS) is False
    assert is_plugin_entitled_for_tenant(tenant, SLUG_WHATSAPP) is False
    assert is_plugin_entitled_for_tenant(tenant, SLUG_META_OAUTH) is True

    # Re-enable parent globally, then disable ONLY WhatsApp for this tenant
    update_platform_plugin_access(
        slug=SLUG_META_SUITE, global_enabled=True, cascade_children=False
    )
    update_platform_plugin_access(
        slug=SLUG_WHATSAPP, tenant_overrides={str(tenant.id): "disable"}
    )
    with schema_context(get_public_schema_name()):
        tenant.refresh_from_db()
    invalidate_tenant_features(tenant.id)

    assert is_plugin_entitled_for_tenant(tenant, SLUG_FACEBOOK_PAGE) is True
    assert is_plugin_entitled_for_tenant(tenant, SLUG_WHATSAPP) is False

    # Cascade children disable -> sets is_enabled=False on all 4 child features
    update_platform_plugin_access(
        slug=SLUG_META_SUITE, global_enabled=False, cascade_children=True
    )
    with schema_context(get_public_schema_name()):
        fb_feat = Feature.objects.get(key="integration_facebook_page")
        assert fb_feat.is_enabled is False

    # Restore global flags
    update_platform_plugin_access(
        slug=SLUG_META_SUITE, global_enabled=True, cascade_children=True
    )


@pytest.mark.django_db
def test_meta_credential_inheritance_and_override():
    _setup_seed()
    _configure_platform_meta_app()

    # Facebook, IG, WhatsApp, and Meta OAuth inherit from meta_suite by default
    fb_creds = resolve_meta_app_credentials(SLUG_FACEBOOK_PAGE)
    assert fb_creds["app_id"] == "meta-app-123"
    assert fb_creds["app_secret"] == "meta-secret-xyz"
    assert fb_creds["use_shared_meta_app"] is True

    oauth_creds = resolve_meta_app_credentials(SLUG_META_OAUTH)
    assert oauth_creds["app_id"] == "meta-app-123"
    assert oauth_creds["app_secret"] == "meta-secret-xyz"

    # Threads inherits threads_app_id / threads_app_secret
    th_creds = resolve_meta_app_credentials(SLUG_THREADS)
    assert th_creds["threads_app_id"] == "threads-app-999"
    assert th_creds["threads_app_secret"] == "threads-secret-999"

    # Per-channel override on meta_oauth takes precedence when use_shared_meta_app=False
    save_platform_plugin_config(
        slug=SLUG_META_OAUTH,
        data={
            "is_enabled": True,
            "public_config": {
                "use_shared_meta_app": False,
                "app_id": "custom-oauth-app",
                "allow_platform_login": True,
            },
            "secrets": {"app_secret": "custom-oauth-secret"},
        },
    )
    overridden = resolve_meta_app_credentials(SLUG_META_OAUTH)
    assert overridden["app_id"] == "custom-oauth-app"
    assert overridden["app_secret"] == "custom-oauth-secret"
    assert overridden["use_shared_meta_app"] is False


# ---------------------------------------------------------------------------
# 2. Login with Facebook / Meta (All 3 Portals + Data Deletion)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_meta_oauth_storefront_staff_platform_and_data_deletion(
    tenant, tenant_domain, tenant_user
):
    _setup_seed()
    _make_tenant_admin(tenant, tenant_user)
    _subscribe_tenant(tenant, "enterprise")
    _configure_platform_meta_app()

    save_platform_plugin_config(
        slug=SLUG_META_OAUTH,
        data={
            "is_enabled": True,
            "public_config": {"allow_platform_login": True},
            "secrets": {},
        },
    )
    with schema_context(tenant.schema_name):
        save_tenant_plugin_config(
            tenant=tenant,
            slug=SLUG_META_OAUTH,
            data={
                "is_enabled": True,
                "public_config": {
                    "use_platform_credentials": True,
                    "allow_storefront_login": True,
                    "allow_staff_login": True,
                },
                "secrets": {},
            },
        )

    assert is_meta_login_available(portal=PORTAL_STOREFRONT, tenant=tenant) is True
    assert is_meta_login_available(portal=PORTAL_TENANT_STAFF, tenant=tenant) is True
    assert is_meta_login_available(portal=PORTAL_PLATFORM) is True

    # A) Storefront login WITHOUT email -> deterministic fallback fb_<id>@facebook.local
    rf = RequestFactory()
    sf_req = rf.get("/api/v1/integrations/meta-auth/start/", HTTP_HOST=tenant_domain.domain)
    auth_url = build_meta_login_authorize_url(
        request=sf_req,
        portal=PORTAL_STOREFRONT,
        tenant=tenant,
        next_path="/account/orders",
    )
    assert "facebook.com" in auth_url and "meta-app-123" in auth_url
    state = urllib.parse.parse_qs(urllib.parse.urlparse(auth_url).query)["state"][0]

    with patch("apps.integrations.services.meta_oauth.meta_graph_request") as mock_graph:
        mock_graph.side_effect = [
            {"access_token": "user-tok-1"},
            {"id": "fb998877", "name": "No Email Shopper"},
        ]
        cb_res = complete_meta_login_callback(code="code123", state=state)
    assert "source=meta" in cb_res["redirect_url"]
    payload = consume_meta_handoff(cb_res["handoff_code"])
    assert payload is not None
    assert payload["portal"] == PORTAL_STOREFRONT
    assert payload["account_id"]

    with schema_context(tenant.schema_name):
        cust = CustomerAccount.objects.get(meta_sub="fb998877")
        assert cust.email == "fb_fb998877@facebook.local"

    # B) Tenant Staff strict match -> succeeds for existing active staff email, fails for unknown
    staff_url = build_meta_login_authorize_url(
        request=sf_req,
        portal=PORTAL_TENANT_STAFF,
        tenant=tenant,
        next_path="/dashboard/overview",
    )
    staff_state = urllib.parse.parse_qs(urllib.parse.urlparse(staff_url).query)["state"][0]
    with patch("apps.integrations.services.meta_oauth.meta_graph_request") as mock_graph:
        mock_graph.side_effect = [
            {"access_token": "staff-tok"},
            {"id": "fb-staff-1", "name": "Owner", "email": tenant_user.email},
        ]
        staff_res = complete_meta_login_callback(code="code-staff", state=staff_state)
    assert "source=meta" in staff_res["redirect_url"]
    with schema_context(tenant.schema_name):
        tenant_user.refresh_from_db()
        assert tenant_user.meta_sub == "fb-staff-1"

    # Unknown staff email -> ValueError
    bad_staff_url = build_meta_login_authorize_url(
        request=sf_req,
        portal=PORTAL_TENANT_STAFF,
        tenant=tenant,
        next_path="/dashboard/overview",
    )
    bad_staff_state = urllib.parse.parse_qs(urllib.parse.urlparse(bad_staff_url).query)[
        "state"
    ][0]
    with patch("apps.integrations.services.meta_oauth.meta_graph_request") as mock_graph:
        mock_graph.side_effect = [
            {"access_token": "bad-tok"},
            {"id": "fb-unknown", "name": "Stranger", "email": "stranger@nowhere.test"},
        ]
        with pytest.raises(ValueError, match="No active workspace staff account"):
            complete_meta_login_callback(code="code-bad", state=bad_staff_state)

    # C) Meta Data Deletion signed_request callback
    client = APIClient()
    sr_payload = (
        base64.urlsafe_b64encode(
            json.dumps({"user_id": "fb-staff-1", "algorithm": "HMAC-SHA256"}).encode("utf-8")
        )
        .decode("utf-8")
        .rstrip("=")
    )
    sig = (
        base64.urlsafe_b64encode(
            hmac.new(b"meta-secret-xyz", sr_payload.encode("utf-8"), hashlib.sha256).digest()
        )
        .decode("utf-8")
        .rstrip("=")
    )
    del_resp = client.post(
        "/api/v1/integrations/meta-auth/data-deletion/",
        {"signed_request": f"{sig}.{sr_payload}"},
        format="json",
    )
    assert del_resp.status_code == 200
    assert "confirmation_code" in del_resp.json()
    with schema_context(tenant.schema_name):
        tenant_user.refresh_from_db()
        assert tenant_user.meta_sub is None


# ---------------------------------------------------------------------------
# 3. Channel Connection, Cross-Tenant Route Collision, Live Previews & Studio
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_meta_channels_connect_collision_preview_crosspost_and_scheduler(
    tenant, tenant_domain, tenant_user
):
    _setup_seed()
    _make_tenant_admin(tenant, tenant_user)
    _subscribe_tenant(tenant, "enterprise")
    _configure_platform_meta_app()

    # Connect Facebook Page via mocked Graph API
    with patch("apps.integrations.services.meta.facebook.meta_graph_request") as mock_fb:
        mock_fb.side_effect = [
            {
                "id": "page-101",
                "name": "SuperMart Demo Page",
                "username": "supermartdemo",
                "category": "Supermarket",
                "about": "Fresh groceries daily",
                "fan_count": 420,
                "followers_count": 510,
                "link": "https://facebook.com/supermartdemo",
                "picture": {"data": {"url": "https://cdn.example/avatar.jpg"}},
                "cover": {"source": "https://cdn.example/cover.jpg"},
            },
            {"success": True},  # subscribed_apps
        ]
        fb_res = connect_facebook_page(
            tenant=tenant, page_id="page-101", page_access_token="fb-page-tok-1"
        )
    assert fb_res["name"] == "SuperMart Demo Page"

    # Cross-tenant hijack protection on MetaChannelRoute
    other_tenant = SimpleNamespace(id=uuid.uuid4())
    with pytest.raises(ValueError, match="already connected to another workspace"):
        register_meta_channel_route(
            tenant=other_tenant,
            channel=MetaChannelRoute.CHANNEL_FACEBOOK_PAGE,
            external_id="page-101",
        )

    # Connect Instagram, Threads, WhatsApp
    with patch("apps.integrations.services.meta.instagram.meta_graph_request") as mock_ig:
        mock_ig.return_value = {
            "id": "ig-202",
            "username": "supermart_ig",
            "name": "SuperMart IG",
            "followers_count": 1200,
            "media_count": 18,
        }
        connect_instagram_account(
            tenant=tenant, ig_account_id="ig-202", access_token="ig-tok-1"
        )

    with patch("apps.integrations.services.meta.threads.threads_graph_request") as mock_th:
        mock_th.return_value = {
            "id": "th-303",
            "username": "supermart_threads",
            "name": "SuperMart Threads",
        }
        connect_threads_account(
            tenant=tenant, threads_user_id="th-303", threads_access_token="th-tok-1"
        )

    with patch("apps.integrations.services.meta.whatsapp.meta_graph_request") as mock_wa:
        mock_wa.side_effect = [
            {
                "id": "wa-phone-404",
                "display_phone_number": "+880 1711-000111",
                "verified_name": "SuperMart Shop",
                "quality_rating": "GREEN",
            },
            {"data": [{"about": "Open 9am-9pm", "description": "Fresh retail"}]},
        ]
        connect_whatsapp_account(
            tenant=tenant,
            phone_number_id="wa-phone-404",
            waba_id="waba-404",
            access_token="wa-tok-1",
        )

    # Create a sample product for 1-click Share Product cross-posting
    with schema_context(tenant.schema_name):
        cat = Category.objects.create(name="Produce", slug="produce")
        unit = Unit.objects.create(name="Piece", short_name="pc")
        product = Product.objects.create(
            name="Organic Honey 500g",
            slug="organic-honey-500g",
            sku="HONEY-500",
            category=cat,
            unit=unit,
            price=Decimal("18.50"),
            cost=Decimal("10.00"),
            is_active=True,
        )

    client = APIClient()
    client.force_authenticate(user=tenant_user)
    headers = {"HTTP_HOST": tenant_domain.domain}

    # Studio overview returns all 4 channels connected
    ov = client.get("/api/v1/integrations/meta/overview/", **headers)
    assert ov.status_code == 200
    assert ov.json()["data"]["channels"]["facebook_page"]["connected"] is True
    assert ov.json()["data"]["channels"]["whatsapp"]["connected"] is True

    # Cross-post immediate + Hybrid Scheduling:
    # 1) Immediate cross-post to Facebook + Threads with linked product
    with (
        patch("apps.integrations.services.meta.facebook.meta_graph_request") as mock_fb_pub,
        patch("apps.integrations.services.meta.threads.threads_graph_request") as mock_th_pub,
    ):
        mock_fb_pub.return_value = {"id": "page-101_9001"}
        mock_th_pub.side_effect = [{"id": "th-container-1"}, {"id": "th-post-1"}]
        post_resp = client.post(
            "/api/v1/integrations/meta/posts/",
            {
                "channels": ["facebook_page", "threads"],
                "product_id": str(product.id),
                "message": "Fresh Organic Honey just arrived!",
            },
            format="json",
            **headers,
        )
    assert post_resp.status_code == 201
    posts_data = post_resp.json()["data"]["items"]
    assert len(posts_data) == 2
    assert all(p["status"] == MetaSocialPost.STATUS_PUBLISHED for p in posts_data)

    # 2) Hybrid scheduling: FB scheduled 2 hours ahead -> Meta Native; Threads -> Celery Local
    future_iso = (timezone.now() + timedelta(hours=2)).isoformat()
    with patch("apps.integrations.services.meta.facebook.meta_graph_request") as mock_fb_sched:
        mock_fb_sched.return_value = {"id": "page-101_sched_1"}
        sched_resp = client.post(
            "/api/v1/integrations/meta/posts/",
            {
                "channels": ["facebook_page", "threads"],
                "message": "Scheduled flash sale!",
                "scheduled_for": future_iso,
            },
            format="json",
            **headers,
        )
    assert sched_resp.status_code == 201
    sched_by_ch = {p["channel"]: p for p in sched_resp.json()["data"]["items"]}
    assert sched_by_ch["facebook_page"]["status"] == MetaSocialPost.STATUS_SCHEDULED_NATIVE
    assert sched_by_ch["threads"]["status"] == MetaSocialPost.STATUS_SCHEDULED_LOCAL

    # Make local scheduled post due now & verify Celery Beat task publishes it
    with schema_context(tenant.schema_name):
        local_post = MetaSocialPost.objects.get(id=sched_by_ch["threads"]["id"])
        local_post.scheduled_for = timezone.now() - timedelta(minutes=1)
        local_post.save(update_fields=["scheduled_for"])

    with patch("apps.integrations.services.meta.threads.threads_graph_request") as mock_th_due:
        mock_th_due.side_effect = [{"id": "th-due-c"}, {"id": "th-due-p"}]
        dispatched = dispatch_due_meta_scheduled_posts()
    assert dispatched["published"] >= 1
    with schema_context(tenant.schema_name):
        local_post.refresh_from_db()
        assert local_post.status == MetaSocialPost.STATUS_PUBLISHED
        assert local_post.external_post_id == "th-due-p"

    # 3) Storefront social_dock returns only channels with show_storefront_widget=True
    with schema_context(tenant.schema_name):
        StorefrontSettings.objects.get_or_create(pk=1)
        save_tenant_plugin_config(
            tenant=tenant,
            slug=SLUG_WHATSAPP,
            data={
                "is_enabled": True,
                "public_config": {
                    "show_storefront_widget": True,
                    "storefront_cta_label": "WhatsApp Us",
                },
            },
        )
    sf_resp = client.get("/api/v1/ecommerce/storefront/config/", **headers)
    assert sf_resp.status_code == 200
    dock = sf_resp.json()["data"]["social_dock"]
    assert dock["enabled"] is True
    assert len(dock["items"]) == 1
    assert dock["items"][0]["channel"] == "whatsapp"
    assert "wa.me/8801711000111" in dock["items"][0]["url"]

    # 4) Read-only tenant enforcement blocks mutations on Meta Studio
    with schema_context(get_public_schema_name()):
        tenant.is_read_only = True
        tenant.save(update_fields=["is_read_only"])
        invalidate_tenant_features(tenant.id)
    try:
        ro_resp = client.post(
            "/api/v1/integrations/meta/posts/",
            {"channels": ["facebook_page"], "message": "Should be blocked"},
            format="json",
            **headers,
        )
        assert ro_resp.status_code == 403
        assert ro_resp.json().get("error_code") == "TENANT_READ_ONLY"
    finally:
        with schema_context(get_public_schema_name()):
            tenant.is_read_only = False
            tenant.save(update_fields=["is_read_only"])
            invalidate_tenant_features(tenant.id)


# ---------------------------------------------------------------------------
# 4. Unified Webhook (HMAC + Challenge), Inbox, Auto-Reply & WhatsApp Alerts
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_meta_webhook_challenge_hmac_inbox_autoreply_and_whatsapp_order_alerts(
    tenant, tenant_domain, tenant_user
):
    _setup_seed()
    _make_tenant_admin(tenant, tenant_user)
    _subscribe_tenant(tenant, "enterprise")
    _configure_platform_meta_app(app_secret="wh-secret-123", verify_token="my-verify-token")

    with patch("apps.integrations.services.meta.facebook.meta_graph_request") as mock_fb:
        mock_fb.side_effect = [
            {"id": "page-555", "name": "Inbox Page"},
            {"success": True},
        ]
        connect_facebook_page(tenant=tenant, page_id="page-555", page_access_token="fb-tok")

    with patch("apps.integrations.services.meta.whatsapp.meta_graph_request") as mock_wa:
        mock_wa.side_effect = [
            {
                "id": "wa-num-555",
                "display_phone_number": "+8801712345678",
                "verified_name": "Demo WA",
            },
            {"data": [{}]},
        ]
        connect_whatsapp_account(
            tenant=tenant,
            phone_number_id="wa-num-555",
            waba_id="waba-555",
            access_token="wa-tok",
        )
    with schema_context(tenant.schema_name):
        save_tenant_plugin_config(
            tenant=tenant,
            slug=SLUG_WHATSAPP,
            data={
                "is_enabled": True,
                "public_config": {
                    "enable_order_notifications": True,
                    "order_confirmed_template": "order_confirmation",
                },
            },
        )

    # Create a keyword auto-reply rule in tenant schema
    with schema_context(tenant.schema_name):
        MetaAutoReplyRule.objects.create(
            channels=[MetaConversationThread.CHANNEL_MESSENGER],
            rule_type=MetaAutoReplyRule.RULE_KEYWORD,
            name="Price Inquiry",
            keywords=["price", "how much"],
            reply_text="Hi {customer_name}, check prices at {storefront_url}!",
            is_active=True,
            priority=10,
        )

    client = APIClient()

    # GET verification challenge
    ch_ok = client.get(
        "/api/v1/integrations/webhooks/meta/",
        {
            "hub.mode": "subscribe",
            "hub.verify_token": "my-verify-token",
            "hub.challenge": "987654321",
        },
    )
    assert ch_ok.status_code == 200
    assert ch_ok.content.decode("utf-8") == "987654321"

    ch_bad = client.get(
        "/api/v1/integrations/webhooks/meta/",
        {
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong-token",
            "hub.challenge": "987654321",
        },
    )
    assert ch_bad.status_code == 403

    # POST Messenger webhook with INVALID signature -> 403
    messenger_payload = {
        "object": "page",
        "entry": [
            {
                "id": "page-555",
                "messaging": [
                    {
                        "sender": {"id": "psid-99"},
                        "recipient": {"id": "page-555"},
                        "message": {"mid": "m_inbound_1", "text": "What is the price?"},
                    }
                ],
            }
        ],
    }
    raw_body = json.dumps(messenger_payload).encode("utf-8")
    bad_sig_resp = client.post(
        "/api/v1/integrations/webhooks/meta/",
        data=raw_body,
        content_type="application/json",
        HTTP_X_HUB_SIGNATURE_256="sha256=deadbeef",
    )
    assert bad_sig_resp.status_code == 403

    # POST Messenger webhook with VALID signature -> ingests message + fires keyword auto-reply
    with (
        patch("apps.integrations.services.meta.inbox_and_webhooks.meta_graph_request") as mock_reply,
        patch("apps.integrations.services.meta.inbox_and_webhooks.broadcast_ws_event"),
        patch("apps.integrations.services.meta.inbox_and_webhooks.emit_notification"),
    ):
        mock_reply.return_value = {"message_id": "m_auto_1"}
        good_resp = client.post(
            "/api/v1/integrations/webhooks/meta/",
            data=raw_body,
            content_type="application/json",
            HTTP_X_HUB_SIGNATURE_256=_sign_hub_body(raw_body, "wh-secret-123"),
        )
    assert good_resp.status_code == 200

    with schema_context(tenant.schema_name):
        thread = MetaConversationThread.objects.get(
            channel=MetaConversationThread.CHANNEL_MESSENGER, external_user_id="psid-99"
        )
        msgs = list(thread.messages.order_by("created_at"))
        assert len(msgs) == 2
        assert msgs[0].direction == MetaMessage.DIR_INBOUND
        assert msgs[1].direction == MetaMessage.DIR_AUTO_REPLY
        assert "check prices at" in msgs[1].text

    # POST WhatsApp inbound + delivery status webhook
    wa_payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "waba-555",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "metadata": {"phone_number_id": "wa-num-555"},
                            "contacts": [
                                {"wa_id": "8801700001111", "profile": {"name": "Ayesha"}}
                            ],
                            "messages": [
                                {
                                    "id": "wamid.in.1",
                                    "from": "8801700001111",
                                    "type": "text",
                                    "text": {"body": "Hello store"},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }
    with (
        patch("apps.integrations.services.meta.inbox_and_webhooks.broadcast_ws_event"),
        patch("apps.integrations.services.meta.inbox_and_webhooks.emit_notification"),
    ):
        summary = process_meta_webhook_payload(wa_payload)
    assert summary["messages"] >= 1
    with schema_context(tenant.schema_name):
        wa_thread = MetaConversationThread.objects.get(
            channel=MetaConversationThread.CHANNEL_WHATSAPP,
            external_user_id="8801700001111",
        )
        assert wa_thread.sender_name == "Ayesha"

    # Automated WhatsApp order alert dispatch
    with patch("apps.integrations.services.meta.whatsapp.meta_graph_request") as mock_tpl_send:
        mock_tpl_send.return_value = {"messages": [{"id": "wamid.order.1"}]}
        sent = send_whatsapp_order_alert(
            tenant=tenant,
            event_kind="order_confirmed",
            customer_phone="+8801700001111",
            customer_name="Ayesha",
            order_number="ORD-1001",
            total_display="USD 45.00",
        )
    assert sent is True
    assert mock_tpl_send.called
