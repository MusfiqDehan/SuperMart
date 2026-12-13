"""Stripe Hosted Checkout & Webhook adapter implementing AbstractPaymentGateway."""

from __future__ import annotations

import hashlib
import hmac
import time
import urllib.parse
from decimal import Decimal
from typing import Any

from django.utils import timezone

from apps.billing.services.base import AbstractPaymentGateway
from apps.integrations.services.http_client import http_request_json

STRIPE_API_BASE = "https://api.stripe.com/v1"

ZERO_DECIMAL_CURRENCIES = frozenset(
    {
        "BIF",
        "CLP",
        "DJF",
        "GNF",
        "JPY",
        "KMF",
        "KRW",
        "MGA",
        "PYG",
        "RWF",
        "UGX",
        "VND",
        "VUV",
        "XAF",
        "XOF",
        "XPF",
    }
)


def to_stripe_minor_units(amount: Decimal | str | float, currency: str) -> int:
    dec = Decimal(str(amount))
    cur = (currency or "USD").upper()
    if cur in ZERO_DECIMAL_CURRENCIES:
        return int(dec.quantize(Decimal("1")))
    return int((dec * Decimal("100")).quantize(Decimal("1")))


def from_stripe_minor_units(amount_minor: int | float | str, currency: str) -> Decimal:
    dec = Decimal(str(amount_minor or 0))
    cur = (currency or "USD").upper()
    if cur in ZERO_DECIMAL_CURRENCIES:
        return dec.quantize(Decimal("0.01"))
    return (dec / Decimal("100")).quantize(Decimal("0.01"))


def verify_stripe_webhook_signature(
    *,
    raw_body: bytes,
    sig_header: str,
    webhook_secret: str,
    tolerance_seconds: int = 300,
) -> bool:
    """Verify Stripe's `Stripe-Signature: t=...,v1=...` HMAC-SHA256 header."""
    if not sig_header or not webhook_secret:
        return False

    timestamp = ""
    signatures: list[str] = []
    for part in sig_header.split(","):
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        k = k.strip()
        v = v.strip()
        if k == "t":
            timestamp = v
        elif k == "v1":
            signatures.append(v)

    if not timestamp or not signatures:
        return False

    try:
        ts_int = int(timestamp)
    except ValueError:
        return False

    if tolerance_seconds > 0 and abs(int(time.time()) - ts_int) > tolerance_seconds:
        return False

    signed_payload = f"{timestamp}.".encode("utf-8") + raw_body
    expected = hmac.new(
        webhook_secret.strip().encode("utf-8"),
        signed_payload,
        hashlib.sha256,
    ).hexdigest()
    return any(hmac.compare_digest(expected, sig) for sig in signatures)


class StripeService(AbstractPaymentGateway):
    """Stripe Checkout Sessions REST API v1 adapter (no external SDK required)."""

    def __init__(
        self,
        *,
        secret_key: str,
        publishable_key: str = "",
        webhook_secret: str = "",
        is_sandbox: bool = True,
        success_url: str = "",
        cancel_url: str = "",
        metadata: dict[str, str] | None = None,
    ):
        self.secret_key = (secret_key or "").strip()
        self.publishable_key = (publishable_key or "").strip()
        self.webhook_secret = (webhook_secret or "").strip()
        self.is_sandbox = bool(is_sandbox)
        self.success_url = success_url
        self.cancel_url = cancel_url
        self.metadata = dict(metadata or {})

    def _auth_headers(self) -> dict[str, str]:
        if not self.secret_key:
            raise ValueError("Stripe Secret Key is required.")
        return {
            "Authorization": f"Bearer {self.secret_key}",
            "Stripe-Version": "2024-06-20",
        }

    def _validate_key_mode(self) -> None:
        if not self.secret_key:
            raise ValueError("Stripe Secret Key is required.")
        is_test_secret = self.secret_key.startswith(("sk_test_", "rk_test_"))
        is_live_secret = self.secret_key.startswith(("sk_live_", "rk_live_"))
        if not (is_test_secret or is_live_secret):
            raise ValueError(
                "Invalid Stripe Secret Key format. Expected a key starting with sk_test_, sk_live_, rk_test_, or rk_live_."
            )
        if self.is_sandbox and is_live_secret:
            raise ValueError(
                "Sandbox Mode is enabled, but a Live Stripe Secret Key (sk_live_/rk_live_) was provided. Disable Sandbox Mode or use a Test key."
            )
        if not self.is_sandbox and is_test_secret:
            raise ValueError(
                "Live Mode is enabled, but a Test Stripe Secret Key (sk_test_/rk_test_) was provided. Enable Sandbox Mode or use a Live key."
            )
        if self.publishable_key:
            if self.is_sandbox and not self.publishable_key.startswith("pk_test_"):
                raise ValueError(
                    "Sandbox Mode requires a Test Publishable Key starting with pk_test_."
                )
            if not self.is_sandbox and not self.publishable_key.startswith("pk_live_"):
                raise ValueError(
                    "Live Mode requires a Live Publishable Key starting with pk_live_."
                )

    def test_connection(self) -> dict[str, Any]:
        self._validate_key_mode()
        _, data = http_request_json(
            "GET",
            f"{STRIPE_API_BASE}/balance",
            headers=self._auth_headers(),
            timeout=20,
        )
        livemode = bool(data.get("livemode", not self.is_sandbox))
        available = data.get("available") or []
        summary_parts = []
        for entry in available[:3]:
            cur = str(entry.get("currency") or "usd").upper()
            amt = from_stripe_minor_units(entry.get("amount", 0), cur)
            summary_parts.append(f"{amt} {cur}")
        balance_text = ", ".join(summary_parts) if summary_parts else "0.00"
        mode_label = "Live" if livemode else "Test / Sandbox"
        return {
            "ok": True,
            "message": f"Stripe {mode_label} credentials verified. Available balance: {balance_text}.",
            "livemode": livemode,
            "balance": balance_text,
            "checked_at": timezone.now().isoformat(),
        }

    def initiate(self, transaction) -> dict[str, Any]:
        """Create a Stripe Hosted Checkout Session for a subscription invoice or storefront order."""
        self._validate_key_mode()
        tran_id = str(getattr(transaction, "tran_id", "") or "").strip()
        amount = Decimal(str(getattr(transaction, "amount", "0")))
        currency = str(getattr(transaction, "currency", "USD") or "USD").upper()
        unit_amount = to_stripe_minor_units(amount, currency)
        if unit_amount <= 0:
            raise ValueError("Stripe payment amount must be greater than zero.")

        product_name = str(
            getattr(transaction, "product_name", "")
            or (
                f"SuperMart {getattr(transaction, 'package_slug', 'Subscription').title()} Plan "
                f"({getattr(transaction, 'billing_cycle', 'monthly')})"
                if getattr(transaction, "package_slug", "")
                else f"Order {tran_id}"
            )
        )[:120]

        customer_email = str(getattr(transaction, "customer_email", "") or "").strip()
        if not customer_email and getattr(transaction, "tenant", None) is not None:
            customer_email = str(getattr(transaction.tenant, "email", "") or "").strip()

        success_url = self.success_url
        if "{CHECKOUT_SESSION_ID}" not in success_url:
            sep = "&" if "?" in success_url else "?"
            success_url = f"{success_url}{sep}session_id={{CHECKOUT_SESSION_ID}}"

        form_body: dict[str, Any] = {
            "mode": "payment",
            "client_reference_id": tran_id,
            "success_url": success_url,
            "cancel_url": self.cancel_url or success_url,
            "line_items[0][price_data][currency]": currency.lower(),
            "line_items[0][price_data][unit_amount]": str(unit_amount),
            "line_items[0][price_data][product_data][name]": product_name,
            "line_items[0][quantity]": "1",
            "metadata[tran_id]": tran_id,
        }
        if customer_email:
            form_body["customer_email"] = customer_email
        for k, v in self.metadata.items():
            if v is not None and str(v).strip() != "":
                form_body[f"metadata[{k}]"] = str(v)

        _, data = http_request_json(
            "POST",
            f"{STRIPE_API_BASE}/checkout/sessions",
            headers=self._auth_headers(),
            form_body=form_body,
            timeout=25,
        )
        checkout_url = str(data.get("url") or "").strip()
        session_id = str(data.get("id") or "").strip()
        if not checkout_url or not session_id:
            raise ValueError("Stripe did not return a hosted checkout URL.")
        return {
            "gateway_url": checkout_url,
            "session_id": session_id,
            "raw": data,
        }

    def validate(self, val_id: str) -> dict[str, Any]:
        """Retrieve a Stripe Checkout Session by ID and return normalized validation state."""
        session_id = (val_id or "").strip()
        if not session_id:
            raise ValueError("Stripe Checkout Session ID is required for validation.")
        encoded = urllib.parse.quote(session_id, safe="")
        _, data = http_request_json(
            "GET",
            f"{STRIPE_API_BASE}/checkout/sessions/{encoded}",
            headers=self._auth_headers(),
            timeout=20,
        )
        payment_status = str(data.get("payment_status") or "").lower()
        session_status = str(data.get("status") or "").lower()
        currency = str(data.get("currency") or "usd").upper()
        amount = from_stripe_minor_units(data.get("amount_total") or 0, currency)
        metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
        tran_id = str(
            data.get("client_reference_id") or metadata.get("tran_id") or ""
        ).strip()
        return {
            "status": "VALID" if payment_status == "paid" else "FAILED",
            "payment_status": payment_status,
            "session_status": session_status,
            "amount": str(amount),
            "currency": currency,
            "tran_id": tran_id,
            "session_id": str(data.get("id") or session_id),
            "payment_intent": str(data.get("payment_intent") or ""),
            "metadata": metadata,
            "raw": data,
        }
