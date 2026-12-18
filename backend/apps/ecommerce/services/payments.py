from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context

from apps.billing.models import PaymentTransaction, TenantPaymentGateway
from apps.billing.services.base import build_callback_urls
from apps.billing.services.factory import get_gateway
from apps.ecommerce.models import EcommerceOrder
from apps.ecommerce.services.checkout import confirm_paid_order


def _tran_id_for(tenant, order: EcommerceOrder) -> str:
    return f"ecom_{tenant.schema_name}_{order.id.hex[:16]}"


def parse_tran_id(tran_id: str) -> tuple[str, str]:
    raw = tran_id or ""
    if not raw.startswith("ecom_"):
        return "", ""
    rest = raw[5:]
    if "_" not in rest:
        return "", ""
    schema_name, order_part = rest.rsplit("_", 1)
    return schema_name, order_part


def initiate_sslcommerz(*, request, order: EcommerceOrder, tenant) -> dict:
    from apps.integrations.registry import SLUG_SSLCOMMERZ
    from apps.integrations.services.gating import (
        is_plugin_entitled_for_tenant,
        is_plugin_runtime_ready,
    )

    if not is_plugin_entitled_for_tenant(tenant, SLUG_SSLCOMMERZ):
        raise ValueError("SSLCommerz is not enabled for this workspace.")

    credentials: dict = {}
    is_sandbox = True

    ready, tcfg = is_plugin_runtime_ready(tenant, SLUG_SSLCOMMERZ)
    if ready and tcfg is not None:
        pub = tcfg.public_config or {}
        sec = tcfg.get_secrets()
        credentials = {
            "store_id": str(pub.get("store_id", "")).strip(),
            "store_password": sec.get("store_password", ""),
        }
        is_sandbox = tcfg.is_sandbox
    else:
        # Backward-compat for existing tenant-owned TenantPaymentGateway rows ONLY.
        # Strictly NEVER fall back to Platform Admin's SSLCommerz credentials!
        legacy_row = TenantPaymentGateway.objects.filter(
            gateway_slug="sslcommerz", is_active=True
        ).first()
        if legacy_row and isinstance(legacy_row.credentials, dict):
            sid = str(legacy_row.credentials.get("store_id") or "").strip()
            spw = str(legacy_row.credentials.get("store_password") or "").strip()
            if sid and spw:
                credentials = {"store_id": sid, "store_password": spw}
                is_sandbox = legacy_row.is_sandbox

    if not credentials.get("store_id") or not credentials.get("store_password"):
        raise ValueError(
            "SSLCommerz merchant credentials are not configured for this store."
        )

    urls = build_callback_urls(request, path_prefix="/api/v1/ecommerce/payments")
    gateway = get_gateway(
        "sslcommerz",
        credentials,
        is_sandbox,
        **urls,
    )
    shipping = order.shipping_snapshot or {}
    txn = PaymentTransaction.objects.create(
        tran_id=_tran_id_for(tenant, order),
        gateway_slug="sslcommerz",
        amount=order.grand_total,
        currency=order.currency,
        status=PaymentTransaction.STATUS_PENDING,
        source_type="ecommerce_order",
        source_id=order.id,
        is_published=True,
    )
    txn.customer_name = shipping.get("full_name") or order.email
    txn.customer_email = order.email
    txn.customer_phone = order.phone
    txn.product_name = f"Store order {order.order_number}"
    txn.shipping_method = "YES"
    txn.cus_add1 = shipping.get("line1") or "N/A"
    txn.cus_city = shipping.get("city") or "Dhaka"
    result = gateway.initiate(txn)
    order.payment_transaction = txn
    order.save(update_fields=["payment_transaction", "updated_at"])
    return {"gateway_url": result["gateway_url"], "tran_id": txn.tran_id}


def initiate_bkash_merchant(*, request, order: EcommerceOrder, tenant) -> dict:
    import urllib.parse

    from apps.integrations.registry import SLUG_BKASH_MERCHANT
    from apps.integrations.services.gating import is_plugin_runtime_ready

    ready, tcfg = is_plugin_runtime_ready(tenant, SLUG_BKASH_MERCHANT)
    if not ready or tcfg is None:
        raise ValueError("bKash Merchant is not enabled or configured for this store.")

    pub = tcfg.public_config or {}
    sec = tcfg.get_secrets()
    credentials = {
        "app_key": str(pub.get("app_key", "")).strip(),
        "app_secret": sec.get("app_secret", ""),
        "username": str(pub.get("username", "")).strip(),
        "password": sec.get("password", ""),
    }

    tran_id = _tran_id_for(tenant, order)
    scheme = "https" if request.is_secure() else "http"
    host = request.get_host()
    callback_url = (
        f"{scheme}://{host}/api/v1/integrations/bkash/callback/"
        f"?scope=storefront&schema={urllib.parse.quote(tenant.schema_name)}"
        f"&tran_id={urllib.parse.quote(tran_id)}"
    )

    gateway = get_gateway(
        "bkash_merchant",
        credentials,
        tcfg.is_sandbox,
        callback_url=callback_url,
        cache_scope=tenant.schema_name,
    )
    txn = PaymentTransaction.objects.create(
        tran_id=tran_id,
        gateway_slug="bkash_merchant",
        amount=order.grand_total,
        currency="BDT",
        status=PaymentTransaction.STATUS_PENDING,
        source_type="ecommerce_order",
        source_id=order.id,
        is_published=True,
    )
    txn.customer_phone = order.phone
    txn.customer_email = order.email
    result = gateway.initiate(txn)
    txn.val_id = str(result.get("payment_id") or "")
    txn.save(update_fields=["val_id", "updated_at"])
    order.payment_transaction = txn
    order.save(update_fields=["payment_transaction", "updated_at"])
    return {
        "gateway_url": result["gateway_url"],
        "tran_id": txn.tran_id,
        "payment_id": result.get("payment_id", ""),
    }


def initiate_stripe(*, request, order: EcommerceOrder, tenant) -> dict:
    import urllib.parse

    from apps.integrations.registry import SLUG_STRIPE
    from apps.integrations.services.gating import is_plugin_runtime_ready

    ready, tcfg = is_plugin_runtime_ready(tenant, SLUG_STRIPE)
    if not ready or tcfg is None:
        raise ValueError("Stripe is not enabled or configured for this store.")

    pub = tcfg.public_config or {}
    sec = tcfg.get_secrets()
    credentials = {
        "publishable_key": str(pub.get("publishable_key", "")).strip(),
        "secret_key": sec.get("secret_key", ""),
        "webhook_secret": sec.get("webhook_secret", ""),
    }

    tran_id = _tran_id_for(tenant, order)
    scheme = "https" if request.is_secure() else "http"
    host = request.get_host()
    base_cb = f"{scheme}://{host}/api/v1/integrations/stripe/callback/"
    q_schema = urllib.parse.quote(tenant.schema_name)
    q_tran = urllib.parse.quote(tran_id)
    success_url = (
        f"{base_cb}?scope=storefront&outcome=success&schema={q_schema}"
        f"&tran_id={q_tran}&session_id={{CHECKOUT_SESSION_ID}}"
    )
    cancel_url = (
        f"{base_cb}?scope=storefront&outcome=cancel&schema={q_schema}&tran_id={q_tran}"
    )

    gateway = get_gateway(
        "stripe",
        credentials,
        tcfg.is_sandbox,
        success_url=success_url,
        cancel_url=cancel_url,
        metadata={
            "scope": "storefront",
            "tenant_schema": tenant.schema_name,
            "tran_id": tran_id,
            "order_number": order.order_number,
        },
    )
    txn = PaymentTransaction.objects.create(
        tran_id=tran_id,
        gateway_slug="stripe",
        amount=order.grand_total,
        currency=order.currency,
        status=PaymentTransaction.STATUS_PENDING,
        source_type="ecommerce_order",
        source_id=order.id,
        is_published=True,
    )
    txn.customer_email = order.email
    txn.product_name = f"Store order {order.order_number}"
    result = gateway.initiate(txn)
    txn.val_id = str(result.get("session_id") or "")
    txn.save(update_fields=["val_id", "updated_at"])
    order.payment_transaction = txn
    order.save(update_fields=["payment_transaction", "updated_at"])
    return {
        "gateway_url": result["gateway_url"],
        "tran_id": txn.tran_id,
        "session_id": result.get("session_id", ""),
    }


def _amounts_match(order: EcommerceOrder, amount_raw, currency: str) -> bool:
    try:
        amount = Decimal(str(amount_raw))
    except (InvalidOperation, TypeError):
        return False
    return amount.quantize(Decimal("0.01")) == Decimal(order.grand_total).quantize(
        Decimal("0.01")
    ) and (not currency or currency == order.currency)


def _resolve_tenant_sslcommerz_credentials(tenant) -> tuple[dict, bool] | None:
    from apps.integrations.registry import SLUG_SSLCOMMERZ
    from apps.integrations.services.gating import is_plugin_runtime_ready

    ready, tcfg = is_plugin_runtime_ready(tenant, SLUG_SSLCOMMERZ)
    if ready and tcfg is not None:
        pub = tcfg.public_config or {}
        sec = tcfg.get_secrets()
        sid = str(pub.get("store_id", "")).strip()
        spw = str(sec.get("store_password", "")).strip()
        if sid and spw:
            return {"store_id": sid, "store_password": spw}, tcfg.is_sandbox
    legacy_row = TenantPaymentGateway.objects.filter(
        gateway_slug="sslcommerz", is_active=True
    ).first()
    if legacy_row and isinstance(legacy_row.credentials, dict):
        sid = str(legacy_row.credentials.get("store_id") or "").strip()
        spw = str(legacy_row.credentials.get("store_password") or "").strip()
        if sid and spw:
            return {"store_id": sid, "store_password": spw}, legacy_row.is_sandbox
    return None


@transaction.atomic
def handle_gateway_callback(
    *, tran_id: str, payload: dict, outcome: str
) -> tuple[EcommerceOrder | None, bool]:
    """Validate and process an SSLCommerz storefront callback.

    Returns ``(order, verified)`` where ``verified`` is True only when the
    payment was authoritatively validated server-side with SSLCommerz.
    """
    schema_name, _ = parse_tran_id(tran_id)
    if not schema_name:
        return None, False
    TenantModel = get_tenant_model()
    with schema_context(get_public_schema_name()):
        tenant = TenantModel.objects.filter(schema_name=schema_name).first()
    if tenant is None:
        return None, False
    with schema_context(tenant.schema_name):
        txn = (
            PaymentTransaction.objects.select_for_update()
            .filter(tran_id=tran_id, source_type="ecommerce_order")
            .first()
        )
        if txn is None:
            return None, False
        order = (
            EcommerceOrder.objects.select_for_update()
            .filter(id=txn.source_id)
            .first()
        )
        if order is None:
            return None, False
        if txn.status == PaymentTransaction.STATUS_SUCCESS:
            return order, True

        if outcome == "success":
            val_id = str(payload.get("val_id") or "").strip()
            if not val_id:
                return order, False
            if (
                PaymentTransaction.objects.filter(val_id=val_id)
                .exclude(pk=txn.pk)
                .exists()
            ):
                return order, False
            resolved = _resolve_tenant_sslcommerz_credentials(tenant)
            if resolved is None:
                return order, False
            creds, is_sandbox = resolved
            try:
                gateway = get_gateway(
                    "sslcommerz",
                    credentials=creds,
                    is_sandbox=is_sandbox,
                    success_url="",
                    fail_url="",
                    cancel_url="",
                    ipn_url="",
                )
                validation = gateway.validate(val_id)
            except Exception:
                return order, False

            status_text = str(validation.get("status") or "").upper()
            validated_tran = str(validation.get("tran_id") or "").strip()
            if status_text not in {"VALID", "VALIDATED"} or validated_tran != txn.tran_id:
                return order, False
            if not _amounts_match(
                order,
                validation.get("amount"),
                str(validation.get("currency") or ""),
            ):
                return order, False

            txn.status = PaymentTransaction.STATUS_SUCCESS
            txn.val_id = val_id
            txn.validated_at = timezone.now()
            txn.gateway_response = {"callback": payload, "validation": validation}
            txn.save()
            confirm_paid_order(order)
            return order, True

        # Do NOT cancel or release stock from unauthenticated browser /fail or /cancel
        # redirects; order expiry cleanup handles unpaid pending_payment orders safely.
        return order, False
