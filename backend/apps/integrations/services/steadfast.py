"""SteadFast Courier API v1 service (Packzy portal) + webhook handler."""

from __future__ import annotations

import re
import secrets
from decimal import Decimal
from typing import Any

from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.ecommerce.models import CourierShipment, EcommerceOrder, OrderStatusEvent
from apps.integrations.registry import SLUG_STEADFAST
from apps.integrations.services.bkash_personal import BD_MOBILE_RE, normalize_bd_phone
from apps.integrations.services.gating import is_plugin_runtime_ready
from apps.integrations.services.http_client import http_request_json

STEADFAST_BASE_URL = "https://portal.packzy.com/api/v1"
FRAUD_CHECK_CACHE_TTL = 300  # 5 minutes


class SteadFastService:
    def __init__(self, *, api_key: str, secret_key: str):
        self.api_key = (api_key or "").strip()
        self.secret_key = (secret_key or "").strip()
        if not self.api_key or not self.secret_key:
            raise ValueError("SteadFast API Key and Secret Key are required.")

    def _headers(self) -> dict[str, str]:
        return {
            "Api-Key": self.api_key,
            "Secret-Key": self.secret_key,
        }

    def get_balance(self) -> dict[str, Any]:
        _, data = http_request_json(
            "GET",
            f"{STEADFAST_BASE_URL}/get_balance",
            headers=self._headers(),
            timeout=15,
        )
        if data.get("status") not in (200, "200", None) and "current_balance" not in data:
            raise ValueError(data.get("message") or "Failed to fetch SteadFast balance.")
        return data

    def create_order(
        self,
        *,
        invoice: str,
        recipient_name: str,
        recipient_phone: str,
        recipient_address: str,
        cod_amount: Decimal | float | int,
        note: str = "",
    ) -> dict[str, Any]:
        payload = {
            "invoice": invoice[:60],
            "recipient_name": recipient_name[:100],
            "recipient_phone": recipient_phone[:20],
            "recipient_address": recipient_address[:250],
            "cod_amount": float(Decimal(str(cod_amount)).quantize(Decimal("0.01"))),
            "note": (note or "")[:250],
        }
        _, data = http_request_json(
            "POST",
            f"{STEADFAST_BASE_URL}/create_order",
            headers=self._headers(),
            json_body=payload,
            timeout=25,
        )
        consignment = data.get("consignment")
        if not isinstance(consignment, dict) or not consignment.get("consignment_id"):
            raise ValueError(
                data.get("message") or "SteadFast did not return a consignment ID."
            )
        return {"request": payload, "response": data, "consignment": consignment}

    def get_status_by_cid(self, consignment_id: str) -> dict[str, Any]:
        _, data = http_request_json(
            "GET",
            f"{STEADFAST_BASE_URL}/status_by_cid/{consignment_id}",
            headers=self._headers(),
            timeout=15,
        )
        return data

    def check_customer_fraud(self, phone: str) -> dict[str, Any]:
        """Query SteadFast's customer delivery history / fraud check API by 11-digit BD phone."""
        normalized = normalize_bd_phone(phone)
        if not BD_MOBILE_RE.match(normalized):
            raise ValueError(
                "Enter a valid 11-digit Bangladesh mobile number (e.g., 017XXXXXXXX)."
            )
        _, data = http_request_json(
            "GET",
            f"{STEADFAST_BASE_URL}/fraud_check/{normalized}",
            headers=self._headers(),
            timeout=15,
        )
        return data

    def test_connection(self) -> dict[str, Any]:
        bal = self.get_balance()
        current = bal.get("current_balance", 0)
        return {
            "ok": True,
            "message": f"SteadFast connected! Current balance: BDT {current}.",
            "balance": current,
            "checked_at": timezone.now().isoformat(),
        }


def get_steadfast_service_for_tenant(tenant) -> tuple[SteadFastService, dict[str, Any]]:
    ready, cfg = is_plugin_runtime_ready(tenant, SLUG_STEADFAST)
    if not ready or cfg is None:
        raise ValueError("SteadFast Courier integration is not enabled or configured.")
    pub = cfg.public_config or {}
    sec = cfg.get_secrets()
    return (
        SteadFastService(
            api_key=str(pub.get("api_key", "")),
            secret_key=sec.get("secret_key", ""),
        ),
        pub,
    )


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return max(0, int(float(value)))
    except (ValueError, TypeError):
        return default


def _parse_fraud_reports(raw_data: dict[str, Any]) -> list[dict[str, Any]]:
    raw = (
        raw_data.get("total_fraud_reports")
        if "total_fraud_reports" in raw_data
        else raw_data.get("frauds")
    )
    if isinstance(raw, list):
        reports: list[dict[str, Any]] = []
        for item in raw[:20]:
            if isinstance(item, dict):
                reports.append(
                    {
                        "name": str(item.get("name") or item.get("merchant_name") or ""),
                        "details": str(
                            item.get("details")
                            or item.get("reason")
                            or item.get("note")
                            or ""
                        ),
                        "created_at": str(item.get("created_at") or item.get("date") or ""),
                    }
                )
            elif item:
                reports.append({"name": "", "details": str(item), "created_at": ""})
        return reports
    return []


def _assess_fraud_risk(
    *,
    total_parcels: int,
    total_delivered: int,
    total_cancelled: int,
    fraud_report_count: int,
) -> tuple[float | None, str, str, str]:
    success_ratio = (
        round((total_delivered / total_parcels) * 100.0, 1)
        if total_parcels > 0
        else None
    )
    if total_parcels == 0 and fraud_report_count == 0:
        return (
            None,
            "no_history",
            "No SteadFast History",
            "No prior parcels found on SteadFast for this number. Confirm order details by phone for large COD orders.",
        )
    if (
        fraud_report_count > 0
        or (total_parcels >= 3 and (success_ratio or 0.0) < 50.0)
        or (total_cancelled >= 5 and (success_ratio or 0.0) < 65.0)
    ):
        return (
            success_ratio,
            "high",
            "High Fraud Risk",
            "High cancellation or fraud report rate detected. Require advance delivery charge or bKash prepayment before dispatching.",
        )
    if total_parcels >= 2 and (success_ratio or 0.0) < 80.0:
        return (
            success_ratio,
            "medium",
            "Moderate Risk",
            "Mixed delivery history. Verify address and availability by phone before booking COD parcel.",
        )
    return (
        success_ratio,
        "low",
        "Trusted Customer",
        "Strong delivery acceptance history on SteadFast. Safe for Cash on Delivery dispatch.",
    )


def _compute_local_store_history(normalized_phone: str) -> dict[str, int]:
    """Summarize this tenant's own order & courier history for the phone number."""
    suffix = normalized_phone[-10:] if len(normalized_phone) >= 10 else normalized_phone
    orders = list(
        EcommerceOrder.objects.filter(
            Q(phone__icontains=normalized_phone) | Q(phone__icontains=suffix)
        ).only("id", "status")
    )
    order_ids = [o.id for o in orders]
    total_orders = len(orders)
    fulfilled_orders = sum(
        1 for o in orders if o.status == EcommerceOrder.STATUS_FULFILLED
    )
    cancelled_orders = sum(
        1 for o in orders if o.status == EcommerceOrder.STATUS_CANCELLED
    )
    courier_delivered = 0
    courier_cancelled = 0
    if order_ids:
        for st in CourierShipment.objects.filter(order_id__in=order_ids).values_list(
            "status", flat=True
        ):
            low = str(st or "").lower()
            if "deliver" in low and "cancel" not in low:
                courier_delivered += 1
            elif "cancel" in low or "return" in low:
                courier_cancelled += 1
    return {
        "total_orders": total_orders,
        "fulfilled_orders": fulfilled_orders,
        "cancelled_orders": cancelled_orders,
        "courier_delivered": courier_delivered,
        "courier_cancelled": courier_cancelled,
    }


def check_customer_fraud_for_tenant(
    *,
    tenant,
    phone: str,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Check SteadFast delivery/fraud history + local store history for a customer mobile number."""
    normalized = normalize_bd_phone(phone)
    if not BD_MOBILE_RE.match(normalized):
        raise ValueError(
            "Enter a valid 11-digit Bangladesh mobile number (e.g., 017XXXXXXXX)."
        )

    service, _ = get_steadfast_service_for_tenant(tenant)
    cache_key = f"supermart:steadfast:fraud:{tenant.schema_name}:{normalized}"

    cached_remote = None if force_refresh else cache.get(cache_key)
    from_cache = False
    if isinstance(cached_remote, dict):
        raw_data = cached_remote
        from_cache = True
    else:
        raw_data = service.check_customer_fraud(normalized)
        cache.set(cache_key, raw_data, timeout=FRAUD_CHECK_CACHE_TTL)

    total_delivered = _safe_int(
        raw_data.get("total_delivered", raw_data.get("Total_delivered", raw_data.get("delivered")))
    )
    total_cancelled = _safe_int(
        raw_data.get("total_cancelled", raw_data.get("Total_cancelled", raw_data.get("cancelled")))
    )
    total_parcels = _safe_int(
        raw_data.get(
            "total_parcels",
            raw_data.get("Total_parcels", raw_data.get("total_delivery")),
        ),
        default=total_delivered + total_cancelled,
    )
    if total_parcels == 0 and (total_delivered + total_cancelled) > 0:
        total_parcels = total_delivered + total_cancelled

    fraud_reports = _parse_fraud_reports(raw_data)
    raw_report_count = raw_data.get("total_fraud_reports")
    fraud_report_count = (
        len(fraud_reports)
        if isinstance(raw_report_count, list)
        else _safe_int(raw_report_count, default=len(fraud_reports))
    )

    success_ratio, risk_level, risk_label, recommendation = _assess_fraud_risk(
        total_parcels=total_parcels,
        total_delivered=total_delivered,
        total_cancelled=total_cancelled,
        fraud_report_count=fraud_report_count,
    )
    local_history = _compute_local_store_history(normalized)

    return {
        "phone": normalized,
        "provider": SLUG_STEADFAST,
        "total_parcels": total_parcels,
        "total_delivered": total_delivered,
        "total_cancelled": total_cancelled,
        "success_ratio": success_ratio,
        "fraud_report_count": fraud_report_count,
        "fraud_reports": fraud_reports,
        "risk_level": risk_level,
        "risk_label": risk_label,
        "recommendation": recommendation,
        "local_history": local_history,
        "cached": from_cache,
        "checked_at": timezone.now().isoformat(),
    }


@transaction.atomic
def dispatch_order_via_steadfast(
    *,
    tenant,
    order: EcommerceOrder,
    recipient_name: str = "",
    recipient_phone: str = "",
    recipient_address: str = "",
    cod_amount: Decimal | None = None,
    note: str = "",
) -> CourierShipment:
    service, pub = get_steadfast_service_for_tenant(tenant)
    shipping = order.shipping_snapshot or {}
    name = (recipient_name or shipping.get("full_name") or order.email).strip()
    phone = (recipient_phone or order.phone or shipping.get("phone") or "").strip()
    address = (
        recipient_address
        or ", ".join(
            part
            for part in [
                shipping.get("line1"),
                shipping.get("line2"),
                shipping.get("city"),
                shipping.get("region"),
            ]
            if part
        )
        or "N/A"
    ).strip()
    if not phone:
        raise ValueError("Recipient phone number is required for SteadFast dispatch.")

    if cod_amount is None:
        cod_amount = (
            order.grand_total
            if order.payment_method == EcommerceOrder.PAYMENT_COD
            else Decimal("0.00")
        )
    delivery_note = (note or pub.get("default_note") or order.notes or "").strip()

    result = service.create_order(
        invoice=order.order_number,
        recipient_name=name,
        recipient_phone=phone,
        recipient_address=address,
        cod_amount=cod_amount,
        note=delivery_note,
    )
    consignment = result["consignment"]
    now = timezone.now()
    status_str = str(consignment.get("status") or "in_review")
    shipment = CourierShipment.objects.create(
        order=order,
        provider=CourierShipment.PROVIDER_STEADFAST,
        consignment_id=str(consignment.get("consignment_id")),
        tracking_code=str(consignment.get("tracking_code") or ""),
        merchant_order_id=order.order_number,
        status=status_str,
        cod_amount=Decimal(str(cod_amount)).quantize(Decimal("0.01")),
        recipient_snapshot={
            "name": name,
            "phone": phone,
            "address": address,
            "note": delivery_note,
        },
        request_payload=result["request"],
        response_payload=result["response"],
        events=[
            {
                "status": status_str,
                "note": "Consignment booked with SteadFast Courier",
                "at": now.isoformat(),
            }
        ],
        last_synced_at=now,
        is_published=True,
    )
    if order.status == EcommerceOrder.STATUS_CONFIRMED:
        order.status = EcommerceOrder.STATUS_FULFILLING
        order.save(update_fields=["status", "updated_at"])
        OrderStatusEvent.objects.create(
            order=order,
            from_status=EcommerceOrder.STATUS_CONFIRMED,
            to_status=EcommerceOrder.STATUS_FULFILLING,
            note=f"Dispatched via SteadFast (Tracking: {shipment.tracking_code or shipment.consignment_id})",
            is_published=True,
        )
    try:
        from apps.integrations.tasks import send_whatsapp_order_notification_task

        if tenant is not None and recipient_phone:
            transaction.on_commit(
                lambda: send_whatsapp_order_notification_task.delay(
                    schema_name=tenant.schema_name,
                    event_kind="order_shipped",
                    customer_phone=recipient_phone,
                    order_number=order.order_number,
                    customer_name=recipient_name or order.email,
                    courier_name="SteadFast Courier",
                    tracking_code=shipment.tracking_code or shipment.consignment_id,
                )
            )
    except Exception:
        pass
    return shipment


@transaction.atomic
def sync_steadfast_shipment(*, tenant, shipment: CourierShipment) -> CourierShipment:
    service, _ = get_steadfast_service_for_tenant(tenant)
    data = service.get_status_by_cid(shipment.consignment_id)
    new_status = str(data.get("delivery_status") or data.get("status") or shipment.status)
    return _apply_steadfast_status_update(
        shipment,
        new_status=new_status,
        note="Manual status sync from SteadFast",
        raw_payload=data,
    )


def _apply_steadfast_status_update(
    shipment: CourierShipment,
    *,
    new_status: str,
    note: str = "",
    raw_payload: dict[str, Any] | None = None,
) -> CourierShipment:
    now = timezone.now()
    events = list(shipment.events or [])
    if new_status != shipment.status or note:
        events.append({"status": new_status, "note": note, "at": now.isoformat()})
    shipment.status = new_status
    shipment.events = events
    shipment.last_synced_at = now
    if raw_payload:
        shipment.response_payload = {**(shipment.response_payload or {}), "latest": raw_payload}
    shipment.save(
        update_fields=["status", "events", "last_synced_at", "response_payload", "updated_at"]
    )
    if new_status.lower() == "delivered" and shipment.order.status != EcommerceOrder.STATUS_FULFILLED:
        order = shipment.order
        prev = order.status
        order.status = EcommerceOrder.STATUS_FULFILLED
        order.fulfilled_at = now
        order.save(update_fields=["status", "fulfilled_at", "updated_at"])
        OrderStatusEvent.objects.create(
            order=order,
            from_status=prev,
            to_status=EcommerceOrder.STATUS_FULFILLED,
            note=f"Delivered by SteadFast ({shipment.tracking_code or shipment.consignment_id})",
            is_published=True,
        )
    return shipment


def process_steadfast_webhook(*, tenant, token: str, payload: dict[str, Any]) -> bool:
    """Validate per-tenant webhook token and update matching CourierShipment."""
    with schema_context(tenant.schema_name):
        ready, cfg = is_plugin_runtime_ready(tenant, SLUG_STEADFAST)
        if not ready or cfg is None:
            return False
        expected_token = cfg.get_secrets().get("webhook_token", "")
        if not expected_token or not secrets.compare_digest(expected_token, str(token or "")):
            return False

        cid = str(payload.get("consignment_id") or "").strip()
        tracking = str(payload.get("tracking_code") or "").strip()
        invoice = str(payload.get("invoice") or "").strip()

        shipment = None
        if cid:
            shipment = CourierShipment.objects.filter(
                provider=CourierShipment.PROVIDER_STEADFAST, consignment_id=cid
            ).first()
        if shipment is None and tracking:
            shipment = CourierShipment.objects.filter(
                provider=CourierShipment.PROVIDER_STEADFAST, tracking_code=tracking
            ).first()
        if shipment is None and invoice:
            shipment = CourierShipment.objects.filter(
                provider=CourierShipment.PROVIDER_STEADFAST, merchant_order_id=invoice
            ).first()
        if shipment is None:
            return True

        new_status = str(payload.get("status") or shipment.status)
        msg = str(payload.get("tracking_message") or "Webhook update from SteadFast")
        _apply_steadfast_status_update(
            shipment, new_status=new_status, note=msg, raw_payload=payload
        )
        return True
