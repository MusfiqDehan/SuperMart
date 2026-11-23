from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context

from apps.billing.models import PaymentTransaction, TenantPaymentGateway
from apps.billing.services.base import build_callback_urls
from apps.billing.services.factory import get_gateway
from apps.ecommerce.models import EcommerceOrder
from apps.ecommerce.services.checkout import confirm_paid_order, release_order_stock
from apps.tenancy.models import Tenant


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
    credentials_row = TenantPaymentGateway.objects.filter(gateway_slug="sslcommerz").first()
    with schema_context(get_public_schema_name()):
        from apps.billing.models import PaymentGateway

        platform_gw = PaymentGateway.objects.filter(slug="sslcommerz").first()
    if credentials_row is None and platform_gw is None:
        raise ValueError("SSLCommerz is not configured.")
    credentials = (credentials_row.credentials if credentials_row else None) or (
        platform_gw.platform_credentials if platform_gw else {}
    )
    is_sandbox = (
        credentials_row.is_sandbox if credentials_row else getattr(platform_gw, "is_sandbox", True)
    )
    urls = build_callback_urls(request, path_prefix="/api/v1/ecommerce/payments")
    gateway = get_gateway(
        "sslcommerz",
        credentials,
        is_sandbox,
        **urls,
    )
    shipping = order.shipping_snapshot or {}
    transaction = PaymentTransaction.objects.create(
        tran_id=_tran_id_for(tenant, order),
        gateway_slug="sslcommerz",
        amount=order.grand_total,
        currency=order.currency,
        status=PaymentTransaction.STATUS_PENDING,
        source_type="ecommerce_order",
        source_id=order.id,
        is_published=True,
    )
    transaction.customer_name = shipping.get("full_name") or order.email
    transaction.customer_email = order.email
    transaction.customer_phone = order.phone
    transaction.product_name = f"Store order {order.order_number}"
    transaction.shipping_method = "YES"
    transaction.cus_add1 = shipping.get("line1") or "N/A"
    transaction.cus_city = shipping.get("city") or "Dhaka"
    result = gateway.initiate(transaction)
    order.payment_transaction = transaction
    order.save(update_fields=["payment_transaction", "updated_at"])
    return {"gateway_url": result["gateway_url"], "tran_id": transaction.tran_id}


def _amounts_match(order: EcommerceOrder, amount_raw, currency: str) -> bool:
    try:
        amount = Decimal(str(amount_raw))
    except (InvalidOperation, TypeError):
        return False
    return amount.quantize(Decimal("0.01")) == Decimal(order.grand_total).quantize(
        Decimal("0.01")
    ) and (not currency or currency == order.currency)


@transaction.atomic
def handle_gateway_callback(*, tran_id: str, payload: dict, outcome: str) -> EcommerceOrder | None:
    schema_name, _ = parse_tran_id(tran_id)
    if not schema_name:
        return None
    TenantModel = get_tenant_model()
    with schema_context(get_public_schema_name()):
        tenant = TenantModel.objects.filter(schema_name=schema_name).first()
    if tenant is None:
        return None
    with schema_context(tenant.schema_name):
        txn = (
            PaymentTransaction.objects.select_for_update()
            .filter(tran_id=tran_id, source_type="ecommerce_order")
            .first()
        )
        if txn is None:
            return None
        order = (
            EcommerceOrder.objects.select_for_update()
            .filter(id=txn.source_id)
            .first()
        )
        if order is None:
            return None
        val_id = str(payload.get("val_id") or "")
        if val_id and PaymentTransaction.objects.filter(val_id=val_id).exclude(pk=txn.pk).exists():
            return order
        if outcome == "success":
            if not _amounts_match(order, payload.get("amount"), payload.get("currency") or ""):
                return order
            txn.status = PaymentTransaction.STATUS_SUCCESS
            txn.val_id = val_id
            txn.validated_at = timezone.now()
            txn.gateway_response = payload
            txn.save()
            confirm_paid_order(order)
        elif outcome == "fail":
            txn.status = PaymentTransaction.STATUS_FAILED
            txn.gateway_response = payload
            txn.save()
            if order.status == EcommerceOrder.STATUS_PENDING_PAYMENT:
                release_order_stock(order, note="Payment failed")
                order.status = EcommerceOrder.STATUS_CANCELLED
                order.save(update_fields=["status", "updated_at"])
        else:
            txn.status = PaymentTransaction.STATUS_CANCELLED
            txn.gateway_response = payload
            txn.save()
            if order.status == EcommerceOrder.STATUS_PENDING_PAYMENT:
                release_order_stock(order, note="Payment cancelled")
                order.status = EcommerceOrder.STATUS_CANCELLED
                order.save(update_fields=["status", "updated_at"])
        return order
