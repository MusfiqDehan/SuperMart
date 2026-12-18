"""Platform SaaS subscription billing helpers."""

from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, schema_context

from apps.billing.models import (
    Package,
    PaymentGateway,
    TenantProductSubscription,
    TenantSubscriptionInvoice,
)
from apps.billing.services.factory import get_gateway
from apps.billing.services.limits_sync import (
    ACTIVE_STATUSES,
    compute_effective_limits,
    sync_tenant_denormalized_limits,
)
from apps.billing.services.base import build_callback_urls
from apps.tenancy.models import PlatformSettings, Tenant
from apps.tenancy.services.features import set_tenant_features
from shared.platform.currency import convert_currency


def _resolve_package(
    *, package_slug: str, software_product_slug: str | None = None
) -> Package:
    qs = Package.objects.filter(slug=package_slug, is_active=True).select_related(
        "software_product"
    )
    if software_product_slug:
        qs = qs.filter(software_product__slug=software_product_slug)
    pkg = qs.first()
    if pkg is None:
        raise ValueError(f"Package '{package_slug}' is not available.")
    return pkg


def _sync_tenant_features_from_subscriptions(tenant: Tenant) -> None:
    limits = compute_effective_limits(tenant)
    set_tenant_features(tenant, sorted(limits.feature_keys))


@transaction.atomic
def activate_tenant_subscription(invoice: TenantSubscriptionInvoice) -> None:
    """Activate or update subscription from a successful invoice."""
    tenant = invoice.tenant
    if tenant is None:
        return

    with schema_context(get_public_schema_name()):
        pkg = (
            Package.objects.filter(slug=invoice.package_slug)
            .select_related("software_product")
            .first()
        )
        if pkg is None:
            return

        live_tenant = Tenant.objects.select_for_update().get(pk=tenant.pk)
        now = timezone.now()

        sub = (
            TenantProductSubscription.objects.filter(
                tenant=live_tenant,
                software_product=pkg.software_product,
                status__in=ACTIVE_STATUSES,
            )
            .select_for_update()
            .first()
        )
        if sub is None:
            sub = TenantProductSubscription(
                tenant=live_tenant,
                software_product=pkg.software_product,
            )
        sub.package = pkg
        sub.status = TenantProductSubscription.STATUS_ACTIVE
        sub.billing_cycle = invoice.billing_cycle
        sub.current_period_start = invoice.period_start or now
        sub.current_period_end = invoice.period_end
        sub.cancelled_at = None
        sub.save()

        live_tenant.is_trial = False
        live_tenant.status = "active"
        live_tenant.plan = pkg.slug
        live_tenant.subscription_start = sub.current_period_start
        live_tenant.subscription_end = sub.current_period_end
        live_tenant.save(
            update_fields=[
                "is_trial",
                "status",
                "plan",
                "subscription_start",
                "subscription_end",
                "updated_at",
            ]
        )
        sync_tenant_denormalized_limits(live_tenant)
        _sync_tenant_features_from_subscriptions(live_tenant)


PLATFORM_SUBSCRIPTION_GATEWAY_ORDER = (
    "stripe",
    "sslcommerz",
    "bkash_merchant",
    "bkash_personal",
)


def _platform_gateway_has_credentials(slug: str, merged: dict) -> bool:
    if slug == "sslcommerz":
        return bool(str(merged.get("store_id") or "").strip() and merged.get("store_password"))
    if slug == "stripe":
        return bool(
            str(merged.get("publishable_key") or "").strip() and merged.get("secret_key")
        )
    if slug == "bkash_merchant":
        return all(merged.get(k) for k in ("app_key", "app_secret", "username", "password"))
    if slug == "bkash_personal":
        from apps.integrations.services.bkash_personal import BD_MOBILE_RE, normalize_bd_phone

        return bool(BD_MOBILE_RE.match(normalize_bd_phone(merged.get("phone_number", ""))))
    return False


def resolve_platform_gateway_credentials(
    slug: str, *, require_subscription_enabled: bool = False
) -> tuple[dict, bool] | None:
    """Resolve (merged_credentials, is_sandbox) for a Platform payment gateway.

    Prefers encrypted ``PlatformIntegrationConfig`` and falls back to legacy
    ``PaymentGateway.platform_credentials`` when present.
    """
    from apps.integrations.models import PlatformIntegrationConfig

    with schema_context(get_public_schema_name()):
        pcfg = PlatformIntegrationConfig.objects.filter(
            slug=slug, is_enabled=True
        ).first()
        if pcfg is not None:
            pub = pcfg.public_config or {}
            default_sub_flag = slug in ("sslcommerz", "stripe")
            if require_subscription_enabled and not pub.get(
                "is_enabled_for_subscriptions", default_sub_flag
            ):
                return None
            sec = pcfg.get_secrets()
            merged = {**pub, **sec}
            if _platform_gateway_has_credentials(slug, merged):
                return merged, pcfg.is_sandbox

        legacy = PaymentGateway.objects.filter(slug=slug, is_active=True).first()
        if legacy is not None and isinstance(legacy.platform_credentials, dict):
            if require_subscription_enabled and not legacy.is_default_for_subscriptions:
                return None
            if _platform_gateway_has_credentials(slug, legacy.platform_credentials):
                return dict(legacy.platform_credentials), legacy.is_sandbox
    return None


def list_platform_subscription_payment_methods() -> list[dict]:
    """Return all Platform payment integrations currently active for SaaS subscription billing."""
    from apps.integrations.services.bkash_personal import get_platform_bkash_personal_info

    methods: list[dict] = []
    labels = {
        "stripe": (
            "Stripe (Card / Apple Pay / Google Pay)",
            "Pay instantly with international credit or debit cards via Stripe",
        ),
        "sslcommerz": (
            "SSLCommerz Online Payment",
            "Cards, Mobile Banking (bKash, Nagad, Rocket) & Net Banking",
        ),
        "bkash_merchant": (
            "bKash (Instant Checkout)",
            "Pay instantly through official bKash Merchant checkout",
        ),
        "bkash_personal": (
            "bKash Personal (Send Money)",
            "Send money via bKash app & submit TrxID for verification",
        ),
    }
    with schema_context(get_public_schema_name()):
        seen: set[str] = set()
        for slug in PLATFORM_SUBSCRIPTION_GATEWAY_ORDER:
            resolved = resolve_platform_gateway_credentials(
                slug, require_subscription_enabled=True
            )
            if resolved is None:
                continue
            label, description = labels[slug]
            entry: dict = {
                "id": slug,
                "label": label,
                "description": description,
            }
            if slug == "bkash_personal":
                info = get_platform_bkash_personal_info()
                if info is None:
                    continue
                entry["meta"] = info
            methods.append(entry)
            seen.add(slug)

        # Fallback: include legacy default PaymentGateway if configured outside integrations
        if not methods:
            legacy = PaymentGateway.objects.filter(
                is_default_for_subscriptions=True, is_active=True
            ).first()
            if legacy and legacy.slug not in seen and (legacy.platform_credentials or {}):
                label, description = labels.get(
                    legacy.slug, (legacy.name or legacy.slug.title(), "Online subscription payment")
                )
                methods.append(
                    {"id": legacy.slug, "label": label, "description": description}
                )
    return methods


def initiate_for_tenant(
    *,
    tenant,
    package_slug: str,
    billing_cycle: str,
    request,
    software_product_slug: str | None = None,
    coupon_code: str = "",
    gateway_slug: str = "",
    bkash_sender_number: str = "",
    bkash_trx_id: str = "",
) -> tuple[str, str, TenantSubscriptionInvoice]:
    """Create pending invoice and initiate gateway. Returns (gateway_url, tran_id, invoice)."""
    import urllib.parse
    from apps.billing.models import PlatformCoupon

    requested_gateway = (gateway_slug or "").strip().lower()

    public_schema = get_public_schema_name()
    with schema_context(public_schema):
        with transaction.atomic():
            live_tenant = Tenant.objects.select_for_update().get(pk=tenant.pk)
            pkg = _resolve_package(
                package_slug=package_slug,
                software_product_slug=software_product_slug,
            )
            if not pkg.is_public or not pkg.is_self_service or pkg.pricing_model == "custom":
                raise ValueError(
                    f"Package '{package_slug}' requires contacting sales for activation."
                )

            if billing_cycle == "yearly":
                amount_usd = pkg.price_yearly
                period_days = 365
            else:
                amount_usd = pkg.price_monthly
                period_days = 30

            applied_coupon = None
            normalized_code = (coupon_code or "").strip().upper()
            if normalized_code:
                from django.db.models import F

                applied_coupon = (
                    PlatformCoupon.objects.select_for_update()
                    .filter(code__iexact=normalized_code)
                    .first()
                )
                if applied_coupon is None:
                    raise ValueError("Invalid coupon code.")
                discount = applied_coupon.calculate_discount(amount_usd, pkg.slug)
                amount_usd = max(Decimal("0.00"), amount_usd - discount)
                PlatformCoupon.objects.filter(pk=applied_coupon.pk).update(
                    used_count=F("used_count") + 1,
                    updated_at=timezone.now(),
                )

            now = timezone.now()
            period_end = now + timedelta(days=period_days)

            if amount_usd <= Decimal("0"):
                tran_id = f"TRIAL-{live_tenant.schema_name.upper()}-{uuid.uuid4().hex[:12].upper()}"
                invoice = TenantSubscriptionInvoice.objects.create(
                    tenant=live_tenant,
                    software_product_slug=pkg.software_product.slug,
                    package_slug=pkg.slug,
                    tran_id=tran_id,
                    amount=Decimal("0"),
                    currency="USD",
                    status=TenantSubscriptionInvoice.STATUS_SUCCESS,
                    billing_cycle=billing_cycle,
                    period_start=now,
                    period_end=period_end,
                    gateway_slug="manual",
                    validated_at=now,
                )
                activate_tenant_subscription(invoice)
                return "", tran_id, invoice

            resolved_slug = ""
            gateway_creds: dict = {}
            gateway_sandbox = True

            if requested_gateway:
                resolved = resolve_platform_gateway_credentials(
                    requested_gateway, require_subscription_enabled=True
                )
                if resolved is None:
                    raise ValueError(
                        f"Payment method '{requested_gateway}' is not enabled for subscription billing."
                    )
                resolved_slug = requested_gateway
                gateway_creds, gateway_sandbox = resolved
            else:
                for candidate_slug in PLATFORM_SUBSCRIPTION_GATEWAY_ORDER:
                    resolved = resolve_platform_gateway_credentials(
                        candidate_slug, require_subscription_enabled=True
                    )
                    if resolved is not None:
                        resolved_slug = candidate_slug
                        gateway_creds, gateway_sandbox = resolved
                        break

                if not resolved_slug:
                    gateway = PaymentGateway.objects.filter(
                        is_default_for_subscriptions=True, is_active=True
                    ).first()
                    if gateway is None or not (gateway.platform_credentials or {}):
                        raise RuntimeError("No subscription payment gateway is configured.")
                    resolved_slug = gateway.slug
                    gateway_creds = gateway.platform_credentials
                    gateway_sandbox = gateway.is_sandbox

            ps = PlatformSettings.objects.first()
            target_currency = ps.default_currency if ps else "USD"
            amount = convert_currency(amount_usd, "USD", target_currency)

            tran_id = (
                f"SUB-{live_tenant.schema_name.upper()}-{uuid.uuid4().hex[:12].upper()}"
            )

            # Manual bKash Personal SaaS subscription payment (awaits Platform Admin verification)
            if resolved_slug == "bkash_personal":
                from apps.integrations.services.bkash_personal import (
                    BD_MOBILE_RE,
                    calculate_extra_charge,
                    normalize_bd_phone,
                    parse_extra_charge_percent,
                )

                sender_norm = normalize_bd_phone(bkash_sender_number)
                trx_clean = (bkash_trx_id or "").strip()
                if not BD_MOBILE_RE.match(sender_norm):
                    raise ValueError(
                        "Enter a valid 11-digit bKash sender mobile number."
                    )
                if len(trx_clean) < 5:
                    raise ValueError(
                        "Enter a valid bKash Transaction ID (TrxID)."
                    )
                pct = parse_extra_charge_percent(
                    gateway_creds.get("extra_charge_percent", "0")
                )
                extra_fee = calculate_extra_charge(amount, pct)
                total_payable = (amount + extra_fee).quantize(Decimal("0.01"))
                invoice = TenantSubscriptionInvoice.objects.create(
                    tenant=live_tenant,
                    software_product_slug=pkg.software_product.slug,
                    package_slug=pkg.slug,
                    tran_id=tran_id,
                    amount=total_payable,
                    currency=target_currency,
                    status=TenantSubscriptionInvoice.STATUS_PENDING,
                    billing_cycle=billing_cycle,
                    period_start=now,
                    period_end=period_end,
                    gateway_slug="bkash_personal",
                    gateway_response={
                        "manual_payment": {
                            "provider": "bkash_personal",
                            "receiver_number": normalize_bd_phone(
                                gateway_creds.get("phone_number", "")
                            ),
                            "sender_number": sender_norm,
                            "trx_id": trx_clean,
                            "base_amount": str(amount),
                            "extra_charge_percent": str(pct),
                            "extra_charge_amount": str(extra_fee),
                            "submitted_at": now.isoformat(),
                        }
                    },
                )
                return "", tran_id, invoice

            invoice = TenantSubscriptionInvoice.objects.create(
                tenant=live_tenant,
                software_product_slug=pkg.software_product.slug,
                package_slug=pkg.slug,
                tran_id=tran_id,
                amount=amount,
                currency=target_currency,
                status=TenantSubscriptionInvoice.STATUS_PENDING,
                billing_cycle=billing_cycle,
                period_start=now,
                period_end=period_end,
                gateway_slug=resolved_slug,
            )

        callbacks = build_callback_urls(request)
        is_secure = (
            request.is_secure()
            if hasattr(request, "is_secure")
            else getattr(request, "scheme", "http") == "https"
        )
        scheme = "https" if is_secure else "http"
        host = request.get_host()

        if resolved_slug == "bkash_merchant":
            cb = (
                f"{scheme}://{host}/api/v1/integrations/bkash/callback/"
                f"?scope=subscription&tran_id={urllib.parse.quote(tran_id)}"
            )
            svc = get_gateway(
                resolved_slug,
                credentials=gateway_creds,
                is_sandbox=gateway_sandbox,
                callback_url=cb,
                cache_scope="platform",
            )
        elif resolved_slug == "stripe":
            base_cb = f"{scheme}://{host}/api/v1/integrations/stripe/callback/"
            q_tran = urllib.parse.quote(tran_id)
            stripe_success = (
                f"{base_cb}?scope=subscription&outcome=success&tran_id={q_tran}"
                f"&session_id={{CHECKOUT_SESSION_ID}}"
            )
            stripe_cancel = (
                f"{base_cb}?scope=subscription&outcome=cancel&tran_id={q_tran}"
            )
            svc = get_gateway(
                resolved_slug,
                credentials=gateway_creds,
                is_sandbox=gateway_sandbox,
                success_url=stripe_success,
                cancel_url=stripe_cancel,
                metadata={
                    "scope": "subscription",
                    "tran_id": tran_id,
                    "tenant_schema": live_tenant.schema_name,
                    "package_slug": pkg.slug,
                },
            )
        else:
            svc = get_gateway(
                resolved_slug,
                credentials=gateway_creds,
                is_sandbox=gateway_sandbox,
                **callbacks,
            )
        invoice.tenant = live_tenant
        result = svc.initiate(invoice)
        gateway_url = result.get("gateway_url", "")
        if not gateway_url:
            invoice.status = TenantSubscriptionInvoice.STATUS_CANCELLED
            invoice.save(update_fields=["status", "updated_at"])
            raise RuntimeError("Failed to initiate payment with the gateway.")
        if result.get("session_id"):
            invoice.gateway_response = {
                **(invoice.gateway_response or {}),
                "stripe_session_id": result["session_id"],
            }
            invoice.save(update_fields=["gateway_response", "updated_at"])
        return gateway_url, tran_id, invoice
