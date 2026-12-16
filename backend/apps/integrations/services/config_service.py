"""Unified save, sync, and live connectivity test service for Platform & Tenant configs."""

from __future__ import annotations

import secrets
from typing import Any

from django.db import transaction
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, schema_context

from apps.billing.models import PaymentGateway, TenantPaymentGateway
from apps.integrations.crypto import merge_secret_updates
from apps.integrations.models import PlatformIntegrationConfig, TenantIntegrationConfig
from apps.integrations.registry import (
    SLUG_BKASH_MERCHANT,
    SLUG_BKASH_PERSONAL,
    SLUG_FACEBOOK_PAGE,
    SLUG_GMAIL_SMTP,
    SLUG_GOOGLE_OAUTH,
    SLUG_INSTAGRAM,
    SLUG_META_OAUTH,
    SLUG_META_SUITE,
    SLUG_PATHAO,
    SLUG_SSLCOMMERZ,
    SLUG_STEADFAST,
    SLUG_STRIPE,
    SLUG_THREADS,
    SLUG_WHATSAPP,
    PluginDefinition,
    get_plugin_definition,
)
from apps.integrations.services.bkash_merchant import BkashMerchantService
from apps.integrations.services.bkash_personal import (
    test_bkash_personal_config,
    validate_bkash_personal_config,
)
from apps.integrations.services.gmail_smtp import test_gmail_smtp_config
from apps.integrations.services.google_oauth import test_google_oauth_config
from apps.integrations.services.pathao import PathaoService
from apps.integrations.services.sslcommerz_adapter import test_sslcommerz_config
from apps.integrations.services.steadfast import SteadFastService
from apps.integrations.services.stripe_service import StripeService
from apps.tenancy.services.audit import TenantAuditService


def _clean_public_config(
    plugin: PluginDefinition,
    existing: dict[str, Any],
    incoming: dict[str, Any] | None,
    *,
    is_platform: bool,
) -> dict[str, Any]:
    allowed = plugin.platform_public_keys if is_platform else plugin.tenant_public_keys
    merged = dict(existing or {})
    for key, val in (incoming or {}).items():
        if key not in allowed:
            continue
        merged[key] = val
    if plugin.slug == SLUG_BKASH_PERSONAL:
        if merged.get("phone_number"):
            extra_flag = merged.get("is_enabled_for_subscriptions")
            merged = validate_bkash_personal_config(merged)
            if is_platform and extra_flag is not None:
                merged["is_enabled_for_subscriptions"] = bool(extra_flag)
    return merged


@transaction.atomic
def save_platform_plugin_config(
    *,
    slug: str,
    data: dict[str, Any],
    request=None,
) -> PlatformIntegrationConfig:
    plugin = get_plugin_definition(slug)
    if plugin is None or not plugin.supports_platform_config:
        raise ValueError(f"Plugin '{slug}' does not support platform-level configuration.")

    with schema_context(get_public_schema_name()):
        cfg, _ = PlatformIntegrationConfig.objects.get_or_create(slug=slug)
        if "is_enabled" in data and data["is_enabled"] is not None:
            cfg.is_enabled = bool(data["is_enabled"])
        if "is_sandbox" in data and data["is_sandbox"] is not None:
            cfg.is_sandbox = bool(data["is_sandbox"])

        cfg.public_config = _clean_public_config(
            plugin,
            cfg.public_config or {},
            data.get("public_config"),
            is_platform=True,
        )
        merged_secrets = merge_secret_updates(
            cfg.get_secrets(),
            data.get("secrets"),
            allowed_keys=plugin.platform_secret_keys,
            clear_keys=set(data.get("clear_secrets") or []),
        )
        if slug == SLUG_META_SUITE and not merged_secrets.get("webhook_verify_token"):
            merged_secrets["webhook_verify_token"] = secrets.token_urlsafe(24)
        cfg.set_secrets(merged_secrets)
        if request is not None and getattr(request, "user", None) and request.user.is_authenticated:
            cfg.updated_by = request.user
        cfg.save()

        # Keep legacy billing.PaymentGateway metadata in sync (non-secret flags only)
        if slug in (SLUG_SSLCOMMERZ, SLUG_BKASH_MERCHANT, SLUG_STRIPE, SLUG_BKASH_PERSONAL):
            gw = PaymentGateway.objects.filter(slug=slug).first()
            if gw is not None:
                gw.is_sandbox = cfg.is_sandbox
                gw.is_active = cfg.is_enabled
                if "is_enabled_for_subscriptions" in (cfg.public_config or {}):
                    gw.is_default_for_subscriptions = bool(
                        cfg.public_config.get("is_enabled_for_subscriptions")
                    ) and cfg.is_enabled
                gw.save(
                    update_fields=[
                        "is_sandbox",
                        "is_active",
                        "is_default_for_subscriptions",
                        "updated_at",
                    ]
                )

        TenantAuditService.log(
            action="platform.integration.config_updated",
            request=request,
            target_type="integration",
            target_id=slug,
            metadata={
                "slug": slug,
                "is_enabled": cfg.is_enabled,
                "is_sandbox": cfg.is_sandbox,
                "configured_secret_fields": cfg.get_configured_secret_keys(),
            },
        )
        return cfg


@transaction.atomic
def save_tenant_plugin_config(
    *,
    tenant,
    slug: str,
    data: dict[str, Any],
    request=None,
) -> TenantIntegrationConfig:
    plugin = get_plugin_definition(slug)
    if plugin is None or not plugin.supports_tenant_config:
        raise ValueError(f"Plugin '{slug}' cannot be configured by tenants.")

    cfg, _ = TenantIntegrationConfig.objects.get_or_create(slug=slug)
    if "is_enabled" in data and data["is_enabled"] is not None:
        cfg.is_enabled = bool(data["is_enabled"])
    if "is_sandbox" in data and data["is_sandbox"] is not None:
        cfg.is_sandbox = bool(data["is_sandbox"])

    cfg.public_config = _clean_public_config(
        plugin,
        cfg.public_config or {},
        data.get("public_config"),
        is_platform=False,
    )
    merged_secrets = merge_secret_updates(
        cfg.get_secrets(),
        data.get("secrets"),
        allowed_keys=plugin.tenant_secret_keys,
        clear_keys=set(data.get("clear_secrets") or []),
    )
    # Auto-provision a strong webhook_token for SteadFast if not yet present
    if slug == SLUG_STEADFAST and not merged_secrets.get("webhook_token"):
        merged_secrets["webhook_token"] = secrets.token_urlsafe(24)

    cfg.set_secrets(merged_secrets)
    if request is not None and getattr(request, "user", None) and request.user.is_authenticated:
        cfg.updated_by = request.user
    cfg.save()

    # Keep legacy TenantPaymentGateway status synced (never storing plaintext secrets there)
    if slug in (SLUG_SSLCOMMERZ, SLUG_BKASH_MERCHANT, SLUG_STRIPE, SLUG_BKASH_PERSONAL):
        TenantPaymentGateway.objects.update_or_create(
            gateway_slug=slug,
            defaults={
                "is_sandbox": cfg.is_sandbox,
                "is_active": cfg.is_enabled,
                "credentials": {"managed_by": "integrations_encrypted"},
            },
        )

    with schema_context(get_public_schema_name()):
        TenantAuditService.log(
            action="tenant.integration.config_updated",
            request=request,
            tenant=tenant,
            target_type="integration",
            target_id=slug,
            metadata={
                "slug": slug,
                "is_enabled": cfg.is_enabled,
                "is_sandbox": cfg.is_sandbox,
                "configured_secret_fields": cfg.get_configured_secret_keys(),
            },
        )
    return cfg


def run_plugin_connection_test(
    *,
    slug: str,
    cfg: PlatformIntegrationConfig | TenantIntegrationConfig | None,
    is_platform: bool,
    extra_params: dict[str, Any] | None = None,
    scope_name: str = "platform",
) -> dict[str, Any]:
    """Execute a live connectivity check for the given plugin and persist the outcome."""
    plugin = get_plugin_definition(slug)
    if plugin is None:
        raise ValueError(f"Unknown plugin '{slug}'.")
    if cfg is None:
        raise ValueError("Please save your plugin credentials before testing.")

    pub = cfg.public_config or {}
    sec = cfg.get_secrets()
    extra = extra_params or {}

    try:
        if slug == SLUG_GOOGLE_OAUTH:
            result = test_google_oauth_config(
                public_config=pub, secrets_dict=sec, is_platform=is_platform
            )
        elif slug == SLUG_GMAIL_SMTP:
            result = test_gmail_smtp_config(
                public_config=pub,
                secrets_dict=sec,
                test_recipient=str(extra.get("test_recipient") or ""),
            )
        elif slug == SLUG_BKASH_PERSONAL:
            result = test_bkash_personal_config(pub)
        elif slug == SLUG_BKASH_MERCHANT:
            svc = BkashMerchantService(
                app_key=str(pub.get("app_key", "")),
                app_secret=sec.get("app_secret", ""),
                username=str(pub.get("username", "")),
                password=sec.get("password", ""),
                is_sandbox=cfg.is_sandbox,
                cache_scope=scope_name,
            )
            result = svc.test_connection()
        elif slug == SLUG_SSLCOMMERZ:
            result = test_sslcommerz_config(
                store_id=str(pub.get("store_id", "")),
                store_password=sec.get("store_password", ""),
                is_sandbox=cfg.is_sandbox,
            )
        elif slug == SLUG_STRIPE:
            svc = StripeService(
                publishable_key=str(pub.get("publishable_key", "")),
                secret_key=sec.get("secret_key", ""),
                webhook_secret=sec.get("webhook_secret", ""),
                is_sandbox=cfg.is_sandbox,
            )
            result = svc.test_connection()
        elif slug == SLUG_STEADFAST:
            svc = SteadFastService(
                api_key=str(pub.get("api_key", "")),
                secret_key=sec.get("secret_key", ""),
            )
            result = svc.test_connection()
        elif slug == SLUG_PATHAO:
            svc = PathaoService(
                client_id=str(pub.get("client_id", "")),
                client_secret=sec.get("client_secret", ""),
                username=str(pub.get("username", "")),
                password=sec.get("password", ""),
                is_sandbox=cfg.is_sandbox,
                cache_scope=scope_name,
            )
            result = svc.test_connection()
        elif slug == SLUG_META_OAUTH:
            from apps.integrations.services.meta_oauth import test_meta_oauth_config

            result = test_meta_oauth_config(
                public_config=pub, secrets_dict=sec, is_platform=is_platform
            )
        elif slug == SLUG_META_SUITE or (
            is_platform
            and slug in (SLUG_FACEBOOK_PAGE, SLUG_INSTAGRAM, SLUG_THREADS, SLUG_WHATSAPP)
        ):
            from apps.integrations.services.meta.client import test_meta_app_credentials

            result = test_meta_app_credentials(slug)
        elif slug == SLUG_FACEBOOK_PAGE:
            from apps.integrations.services.meta.facebook import test_facebook_page_config

            result = test_facebook_page_config(public_config=pub, secrets_dict=sec)
        elif slug == SLUG_INSTAGRAM:
            from apps.integrations.services.meta.instagram import test_instagram_config

            result = test_instagram_config(public_config=pub, secrets_dict=sec)
        elif slug == SLUG_THREADS:
            from apps.integrations.services.meta.threads import test_threads_config

            result = test_threads_config(public_config=pub, secrets_dict=sec)
        elif slug == SLUG_WHATSAPP:
            from apps.integrations.services.meta.whatsapp import test_whatsapp_config

            result = test_whatsapp_config(public_config=pub, secrets_dict=sec)
        else:
            raise ValueError(f"Connection test not supported for '{slug}'.")

        cfg.last_tested_at = timezone.now()
        cfg.last_test_status = cfg.TEST_STATUS_SUCCESS
        cfg.last_test_message = str(result.get("message") or "Connection verified.")
        cfg.save(
            update_fields=[
                "last_tested_at",
                "last_test_status",
                "last_test_message",
                "updated_at",
            ]
        )
        return result
    except Exception as exc:
        cfg.last_tested_at = timezone.now()
        cfg.last_test_status = cfg.TEST_STATUS_ERROR
        cfg.last_test_message = str(exc)[:500]
        cfg.save(
            update_fields=[
                "last_tested_at",
                "last_test_status",
                "last_test_message",
                "updated_at",
            ]
        )
        raise
