"""bKash Personal manual Send Money checkout & Admin verification workflow."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.billing.models import PaymentTransaction
from apps.ecommerce.models import (
    EcommerceOrder,
    ManualPaymentSubmission,
    OrderStatusEvent,
    StockReservation,
)
from apps.ecommerce.services.checkout import confirm_paid_order, release_order_stock
from apps.integrations.registry import SLUG_BKASH_PERSONAL
from apps.integrations.services.gating import is_plugin_runtime_ready

BD_MOBILE_RE = re.compile(r"^01[3-9]\d{8}$")


def normalize_bd_phone(raw: str) -> str:
    digits = re.sub(r"[\s\-()]", "", str(raw or "").strip())
    if digits.startswith("+88"):
        digits = digits[3:]
    elif digits.startswith("88") and len(digits) == 13:
        digits = digits[2:]
    return digits


def parse_extra_charge_percent(raw: Any) -> Decimal:
    if raw is None or str(raw).strip() == "":
        return Decimal("0.00")
    try:
        pct = Decimal(str(raw).strip())
    except InvalidOperation as exc:
        raise ValueError("Extra charge percentage must be a valid number.") from exc
    if pct < Decimal("0") or pct > Decimal("5"):
        raise ValueError("Extra charge percentage must be between 0% and 5%.")
    return pct.quantize(Decimal("0.01"))


def calculate_extra_charge(amount: Decimal, percent: Decimal) -> Decimal:
    if percent <= Decimal("0") or amount <= Decimal("0"):
        return Decimal("0.00")
    return (Decimal(amount) * percent / Decimal("100")).quantize(Decimal("0.01"))


def validate_bkash_personal_config(public_config: dict[str, Any]) -> dict[str, Any]:
    phone = normalize_bd_phone(public_config.get("phone_number", ""))
    if not BD_MOBILE_RE.match(phone):
        raise ValueError(
            "Enter a valid 11-digit Bangladesh bKash number (e.g., 017XXXXXXXX)."
        )
    account_type = str(public_config.get("account_type") or "personal").strip().lower()
    if account_type not in {"personal", "agent"}:
        raise ValueError("Account type must be 'personal' or 'agent'.")
    pct = parse_extra_charge_percent(public_config.get("extra_charge_percent", "0"))
    instructions = str(public_config.get("instructions") or "").strip()[:1000]
    return {
        "phone_number": phone,
        "account_type": account_type,
        "extra_charge_percent": str(pct),
        "instructions": instructions,
    }


def get_public_bkash_personal_info(tenant) -> dict[str, Any] | None:
    """Return non-sensitive checkout display details iff entitled & active."""
    ready, cfg = is_plugin_runtime_ready(tenant, SLUG_BKASH_PERSONAL)
    if not ready or cfg is None:
        return None
    pub = cfg.public_config or {}
    phone = normalize_bd_phone(pub.get("phone_number", ""))
    if not BD_MOBILE_RE.match(phone):
        return None
    qr_url = None
    try:
        from shared.services.asset_attachment import serialize_asset_summary

        asset = serialize_asset_summary(cfg.get_qr_image_asset())
        qr_url = asset.get("url") if asset else None
    except Exception:
        qr_url = None
    return {
        "phone_number": phone,
        "account_type": str(pub.get("account_type") or "personal"),
        "extra_charge_percent": str(pub.get("extra_charge_percent") or "0"),
        "instructions": str(pub.get("instructions") or ""),
        "qr_image_url": qr_url,
    }


def get_platform_bkash_personal_info() -> dict[str, Any] | None:
    """Return non-sensitive Platform bKash Personal details if active for SaaS billing."""
    from django_tenants.utils import get_public_schema_name, schema_context
    from apps.integrations.services.gating import is_platform_plugin_ready

    with schema_context(get_public_schema_name()):
        ready, cfg = is_platform_plugin_ready(SLUG_BKASH_PERSONAL)
        if not ready or cfg is None:
            return None
        pub = cfg.public_config or {}
        if not pub.get("is_enabled_for_subscriptions", False):
            return None
        phone = normalize_bd_phone(pub.get("phone_number", ""))
        if not BD_MOBILE_RE.match(phone):
            return None
        qr_url = None
        try:
            from shared.services.asset_attachment import serialize_asset_summary

            asset = serialize_asset_summary(cfg.get_qr_image_asset())
            qr_url = asset.get("url") if asset else None
        except Exception:
            qr_url = None
        return {
            "phone_number": phone,
            "account_type": str(pub.get("account_type") or "personal"),
            "extra_charge_percent": str(pub.get("extra_charge_percent") or "0"),
            "instructions": str(pub.get("instructions") or ""),
            "qr_image_url": qr_url,
        }


def test_bkash_personal_config(public_config: dict[str, Any]) -> dict[str, Any]:
    validated = validate_bkash_personal_config(public_config)
    return {
        "ok": True,
        "message": (
            f"bKash {validated['account_type'].title()} ({validated['phone_number']}) "
            f"is valid and ready for checkout (extra fee: {validated['extra_charge_percent']}%)."
        ),
        "checked_at": timezone.now().isoformat(),
    }


@transaction.atomic
def verify_bkash_personal_order(
    *,
    order: EcommerceOrder,
    action: str,
    actor=None,
    note: str = "",
) -> EcommerceOrder:
    """Approve or reject a pending bKash Personal payment submission."""
    order = EcommerceOrder.objects.select_for_update().get(pk=order.pk)
    submission = ManualPaymentSubmission.objects.select_for_update().filter(order=order).first()
    if submission is None:
        raise ValueError("This order has no manual bKash Personal payment submission.")
    if submission.status != ManualPaymentSubmission.STATUS_PENDING:
        raise ValueError(f"Payment submission has already been {submission.status}.")

    clean_action = (action or "").strip().lower()
    if clean_action not in {"approve", "reject"}:
        raise ValueError("Action must be 'approve' or 'reject'.")

    now = timezone.now()
    submission.verified_by_id = getattr(actor, "id", None)
    submission.verified_at = now
    submission.note = (note or "").strip()[:500]

    if clean_action == "approve":
        submission.status = ManualPaymentSubmission.STATUS_APPROVED
        submission.save(
            update_fields=["status", "verified_by_id", "verified_at", "note", "updated_at"]
        )
        if order.payment_transaction_id:
            PaymentTransaction.objects.filter(pk=order.payment_transaction_id).update(
                status=PaymentTransaction.STATUS_SUCCESS,
                val_id=submission.trx_id,
                validated_at=now,
            )
        confirm_paid_order(order)
        OrderStatusEvent.objects.create(
            order=order,
            from_status=EcommerceOrder.STATUS_PENDING_VERIFICATION,
            to_status=order.status,
            note=f"bKash Personal TrxID {submission.trx_id} approved. {submission.note}".strip(),
            is_published=True,
        )
    else:
        submission.status = ManualPaymentSubmission.STATUS_REJECTED
        submission.save(
            update_fields=["status", "verified_by_id", "verified_at", "note", "updated_at"]
        )
        if order.payment_transaction_id:
            PaymentTransaction.objects.filter(pk=order.payment_transaction_id).update(
                status=PaymentTransaction.STATUS_FAILED,
            )
        release_order_stock(order, note=f"bKash Personal payment rejected: {submission.note}")
        previous = order.status
        order.status = EcommerceOrder.STATUS_CANCELLED
        order.save(update_fields=["status", "updated_at"])
        StockReservation.objects.filter(
            order=order, status=StockReservation.STATUS_RESERVED
        ).update(status=StockReservation.STATUS_RELEASED, released_at=now)
        OrderStatusEvent.objects.create(
            order=order,
            from_status=previous,
            to_status=order.status,
            note=f"bKash Personal TrxID {submission.trx_id} rejected. {submission.note}".strip(),
            is_published=True,
        )

    order.refresh_from_db()
    return order
