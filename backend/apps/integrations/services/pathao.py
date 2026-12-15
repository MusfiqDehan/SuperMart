"""Pathao Courier Merchant API service (OAuth2, locations, price plan, orders, webhooks)."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from decimal import Decimal
from typing import Any

from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.ecommerce.models import CourierShipment, EcommerceOrder, OrderStatusEvent
from apps.integrations.registry import SLUG_PATHAO
from apps.integrations.services.gating import is_plugin_runtime_ready
from apps.integrations.services.http_client import http_request_json

PATHAO_SANDBOX_BASE = "https://courier-api-sandbox.pathao.com"
PATHAO_LIVE_BASE = "https://api-hermes.pathao.com"


class PathaoService:
    def __init__(
        self,
        *,
        client_id: str,
        client_secret: str,
        username: str,
        password: str,
        is_sandbox: bool = True,
        cache_scope: str = "default",
    ):
        self.client_id = (client_id or "").strip()
        self.client_secret = (client_secret or "").strip()
        self.username = (username or "").strip()
        self.password = (password or "").strip()
        self.is_sandbox = bool(is_sandbox)
        self.cache_scope = cache_scope
        self._base = PATHAO_SANDBOX_BASE if self.is_sandbox else PATHAO_LIVE_BASE
        if not all([self.client_id, self.client_secret, self.username, self.password]):
            raise ValueError(
                "Pathao Client ID, Client Secret, Username, and Password are required."
            )

    @property
    def _token_cache_key(self) -> str:
        mode = "sandbox" if self.is_sandbox else "live"
        return f"supermart:pathao:token:{self.cache_scope}:{mode}:{self.client_id[:8]}"

    def get_access_token(self, *, force_refresh: bool = False) -> str:
        if not force_refresh:
            cached = cache.get(self._token_cache_key)
            if cached:
                return str(cached)
        _, data = http_request_json(
            "POST",
            f"{self._base}/aladdin/api/v1/issue-token",
            json_body={
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "username": self.username,
                "password": self.password,
                "grant_type": "password",
            },
            timeout=20,
        )
        token = data.get("access_token")
        if not token:
            raise ValueError(data.get("message") or "Pathao OAuth2 token request failed.")
        expires_in = int(data.get("expires_in") or 3600)
        cache.set(self._token_cache_key, token, timeout=max(300, expires_in - 300))
        return str(token)

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.get_access_token()}"}

    def list_stores(self) -> list[dict[str, Any]]:
        _, data = http_request_json(
            "GET",
            f"{self._base}/aladdin/api/v1/stores",
            headers=self._headers(),
            timeout=15,
        )
        inner = data.get("data", data)
        if isinstance(inner, dict):
            return list(inner.get("data", []))
        return list(inner) if isinstance(inner, list) else []

    def list_cities(self) -> list[dict[str, Any]]:
        key = f"supermart:pathao:cities:{'sb' if self.is_sandbox else 'live'}"
        cached = cache.get(key)
        if isinstance(cached, list):
            return cached
        _, data = http_request_json(
            "GET",
            f"{self._base}/aladdin/api/v1/city-list",
            headers=self._headers(),
            timeout=15,
        )
        items = (data.get("data") or {}).get("data", [])
        if isinstance(items, list) and items:
            cache.set(key, items, timeout=86400)
        return items if isinstance(items, list) else []

    def list_zones(self, city_id: int) -> list[dict[str, Any]]:
        key = f"supermart:pathao:zones:{'sb' if self.is_sandbox else 'live'}:{city_id}"
        cached = cache.get(key)
        if isinstance(cached, list):
            return cached
        _, data = http_request_json(
            "GET",
            f"{self._base}/aladdin/api/v1/cities/{int(city_id)}/zone-list",
            headers=self._headers(),
            timeout=15,
        )
        items = (data.get("data") or {}).get("data", [])
        if isinstance(items, list) and items:
            cache.set(key, items, timeout=86400)
        return items if isinstance(items, list) else []

    def list_areas(self, zone_id: int) -> list[dict[str, Any]]:
        key = f"supermart:pathao:areas:{'sb' if self.is_sandbox else 'live'}:{zone_id}"
        cached = cache.get(key)
        if isinstance(cached, list):
            return cached
        _, data = http_request_json(
            "GET",
            f"{self._base}/aladdin/api/v1/zones/{int(zone_id)}/area-list",
            headers=self._headers(),
            timeout=15,
        )
        items = (data.get("data") or {}).get("data", [])
        if isinstance(items, list) and items:
            cache.set(key, items, timeout=86400)
        return items if isinstance(items, list) else []

    def calculate_price(
        self,
        *,
        store_id: int,
        recipient_city: int,
        recipient_zone: int,
        item_type: int = 2,
        delivery_type: int = 48,
        item_weight: float = 0.5,
    ) -> dict[str, Any]:
        _, data = http_request_json(
            "POST",
            f"{self._base}/aladdin/api/v1/merchant/price-plan",
            headers=self._headers(),
            json_body={
                "store_id": int(store_id),
                "item_type": int(item_type),
                "delivery_type": int(delivery_type),
                "item_weight": float(item_weight),
                "recipient_city": int(recipient_city),
                "recipient_zone": int(recipient_zone),
            },
            timeout=15,
        )
        return data.get("data") or data

    def create_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        _, data = http_request_json(
            "POST",
            f"{self._base}/aladdin/api/v1/orders",
            headers=self._headers(),
            json_body=payload,
            timeout=25,
        )
        inner = data.get("data") or {}
        if not inner.get("consignment_id"):
            raise ValueError(data.get("message") or "Pathao order creation failed.")
        return {"request": payload, "response": data, "data": inner}

    def get_order_info(self, consignment_id: str) -> dict[str, Any]:
        _, data = http_request_json(
            "GET",
            f"{self._base}/aladdin/api/v1/orders/{consignment_id}/info",
            headers=self._headers(),
            timeout=15,
        )
        return data.get("data") or data

    def test_connection(self) -> dict[str, Any]:
        self.get_access_token(force_refresh=True)
        stores = self.list_stores()
        mode = "Sandbox" if self.is_sandbox else "Live"
        return {
            "ok": True,
            "message": f"Pathao ({mode}) connected! Found {len(stores)} pickup store(s).",
            "stores": [
                {
                    "store_id": str(s.get("store_id", "")),
                    "store_name": str(s.get("store_name", "")),
                    "store_address": str(s.get("store_address", "")),
                }
                for s in stores
            ],
            "checked_at": timezone.now().isoformat(),
        }


def get_pathao_service_for_tenant(tenant) -> tuple[PathaoService, dict[str, Any]]:
    ready, cfg = is_plugin_runtime_ready(tenant, SLUG_PATHAO)
    if not ready or cfg is None:
        raise ValueError("Pathao Courier integration is not enabled or configured.")
    pub = cfg.public_config or {}
    sec = cfg.get_secrets()
    return (
        PathaoService(
            client_id=str(pub.get("client_id", "")),
            client_secret=sec.get("client_secret", ""),
            username=str(pub.get("username", "")),
            password=sec.get("password", ""),
            is_sandbox=cfg.is_sandbox,
            cache_scope=tenant.schema_name,
        ),
        pub,
    )


@transaction.atomic
def dispatch_order_via_pathao(
    *,
    tenant,
    order: EcommerceOrder,
    store_id: int | str | None = None,
    recipient_name: str = "",
    recipient_phone: str = "",
    recipient_address: str = "",
    recipient_city: int = 0,
    recipient_zone: int = 0,
    recipient_area: int | None = None,
    delivery_type: int | None = None,
    item_type: int | None = None,
    item_quantity: int | None = None,
    item_weight: float = 0.5,
    amount_to_collect: Decimal | None = None,
    special_instruction: str = "",
    item_description: str = "",
) -> CourierShipment:
    service, pub = get_pathao_service_for_tenant(tenant)
    resolved_store = store_id or pub.get("store_id")
    if not resolved_store:
        raise ValueError("Pathao Pickup Store ID is required. Configure a default store or pick one.")
    if not recipient_city or not recipient_zone:
        raise ValueError("Pathao recipient city and zone are required.")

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
    if len(address) < 10:
        address = f"{address} — Bangladesh"

    if amount_to_collect is None:
        amount_to_collect = (
            order.grand_total
            if order.payment_method == EcommerceOrder.PAYMENT_COD
            else Decimal("0.00")
        )
    qty = item_quantity or max(1, order.lines.count())
    desc = item_description or ", ".join(
        line.name for line in order.lines.all()[:5]
    )[:200]

    payload: dict[str, Any] = {
        "store_id": int(resolved_store),
        "merchant_order_id": order.order_number,
        "recipient_name": name[:100],
        "recipient_phone": phone[:20],
        "recipient_address": address[:220],
        "recipient_city": int(recipient_city),
        "recipient_zone": int(recipient_zone),
        "delivery_type": int(delivery_type or pub.get("default_delivery_type") or 48),
        "item_type": int(item_type or pub.get("default_item_type") or 2),
        "special_instruction": (special_instruction or order.notes or "")[:200],
        "item_quantity": int(qty),
        "item_weight": float(item_weight or 0.5),
        "amount_to_collect": int(round(float(Decimal(str(amount_to_collect))))),
        "item_description": desc,
    }
    if recipient_area:
        payload["recipient_area"] = int(recipient_area)

    result = service.create_order(payload)
    inner = result["data"]
    now = timezone.now()
    status_str = str(inner.get("order_status") or "Pending")
    fee_raw = inner.get("delivery_fee")
    fee = Decimal(str(fee_raw)).quantize(Decimal("0.01")) if fee_raw is not None else None

    shipment = CourierShipment.objects.create(
        order=order,
        provider=CourierShipment.PROVIDER_PATHAO,
        consignment_id=str(inner.get("consignment_id")),
        tracking_code=str(inner.get("consignment_id")),
        merchant_order_id=str(inner.get("merchant_order_id") or order.order_number),
        status=status_str,
        cod_amount=Decimal(str(amount_to_collect)).quantize(Decimal("0.01")),
        delivery_fee=fee,
        recipient_snapshot={
            "name": name,
            "phone": phone,
            "address": address,
            "city": recipient_city,
            "zone": recipient_zone,
            "area": recipient_area,
        },
        request_payload=result["request"],
        response_payload=result["response"],
        events=[
            {
                "status": status_str,
                "note": "Consignment booked with Pathao Courier",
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
            note=f"Dispatched via Pathao (Consignment: {shipment.consignment_id})",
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
                    courier_name="Pathao Courier",
                    tracking_code=shipment.consignment_id,
                )
            )
    except Exception:
        pass
    return shipment


@transaction.atomic
def sync_pathao_shipment(*, tenant, shipment: CourierShipment) -> CourierShipment:
    service, _ = get_pathao_service_for_tenant(tenant)
    info = service.get_order_info(shipment.consignment_id)
    new_status = str(info.get("order_status") or shipment.status)
    return _apply_pathao_status_update(
        shipment,
        new_status=new_status,
        note="Manual status sync from Pathao",
        raw_payload=info,
    )


def _apply_pathao_status_update(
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
            note=f"Delivered by Pathao ({shipment.consignment_id})",
            is_published=True,
        )
    return shipment


def process_pathao_webhook(
    *,
    tenant,
    signature: str,
    raw_body: bytes,
    payload: dict[str, Any],
) -> tuple[bool, str]:
    """Verify Pathao webhook signature and update CourierShipment.

    Returns (ok, integration_secret_header_value).
    """
    with schema_context(tenant.schema_name):
        ready, cfg = is_plugin_runtime_ready(tenant, SLUG_PATHAO)
        if not ready or cfg is None:
            return False, ""
        secret = cfg.get_secrets().get("webhook_secret", "")
        if not secret:
            return False, ""

        # Pathao sends X-PATHAO-Signature as either direct secret or HMAC-SHA256 hex digest.
        sig = (signature or "").strip()
        expected_hmac = hmac.new(
            secret.encode("utf-8"), raw_body, hashlib.sha256
        ).hexdigest()
        valid = bool(sig) and (
            secrets.compare_digest(sig, secret)
            or secrets.compare_digest(sig.lower(), expected_hmac.lower())
        )
        if not valid:
            return False, ""

        event_name = str(payload.get("event") or "").strip().lower()
        if event_name == "webhook_integration":
            return True, secret

        cid = str(payload.get("consignment_id") or "").strip()
        merchant_oid = str(payload.get("merchant_order_id") or "").strip()
        shipment = None
        if cid:
            shipment = CourierShipment.objects.filter(
                provider=CourierShipment.PROVIDER_PATHAO, consignment_id=cid
            ).first()
        if shipment is None and merchant_oid:
            shipment = CourierShipment.objects.filter(
                provider=CourierShipment.PROVIDER_PATHAO, merchant_order_id=merchant_oid
            ).first()
        if shipment is None:
            return True, secret

        new_status = str(payload.get("order_status") or event_name or shipment.status)
        reason = str(payload.get("reason") or f"Pathao webhook event: {event_name or new_status}")
        _apply_pathao_status_update(
            shipment, new_status=new_status, note=reason, raw_payload=payload
        )
        return True, secret
