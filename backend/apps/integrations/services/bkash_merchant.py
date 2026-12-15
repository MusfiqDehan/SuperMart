"""Official bKash Merchant Tokenized Checkout API v1.2.0-beta service."""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any

from django.core.cache import cache
from django.utils import timezone

from apps.billing.services.base import AbstractPaymentGateway
from apps.integrations.services.http_client import http_request_json

logger = logging.getLogger(__name__)

BKASH_SANDBOX_BASE = "https://tokenized.sandbox.bka.sh/v1.2.0-beta"
BKASH_LIVE_BASE = "https://tokenized.pay.bka.sh/v1.2.0-beta"


class BkashMerchantService(AbstractPaymentGateway):
    """bKash Tokenized Checkout API adapter implementing AbstractPaymentGateway."""

    def __init__(
        self,
        *,
        app_key: str,
        app_secret: str,
        username: str,
        password: str,
        is_sandbox: bool = True,
        callback_url: str = "",
        cache_scope: str = "platform",
    ):
        self.app_key = app_key.strip()
        self.app_secret = app_secret.strip()
        self.username = username.strip()
        self.password = password.strip()
        self.is_sandbox = bool(is_sandbox)
        self.callback_url = callback_url
        self.cache_scope = cache_scope
        self._base = BKASH_SANDBOX_BASE if self.is_sandbox else BKASH_LIVE_BASE

    @property
    def _token_cache_key(self) -> str:
        mode = "sandbox" if self.is_sandbox else "live"
        return f"supermart:bkash:id_token:{self.cache_scope}:{mode}:{self.app_key[:8]}"

    def grant_token(self, *, force_refresh: bool = False) -> str:
        if not force_refresh:
            cached = cache.get(self._token_cache_key)
            if cached:
                return str(cached)

        _, data = http_request_json(
            "POST",
            f"{self._base}/tokenized/checkout/token/grant",
            headers={
                "username": self.username,
                "password": self.password,
            },
            json_body={
                "app_key": self.app_key,
                "app_secret": self.app_secret,
            },
            timeout=20,
        )
        token = data.get("id_token")
        if not token or data.get("statusCode") not in (None, "0000"):
            raise ValueError(
                data.get("statusMessage") or "bKash token grant failed."
            )
        # bKash tokens expire after 3600s; cache safely for 50 minutes.
        cache.set(self._token_cache_key, token, timeout=3000)
        return str(token)

    def _auth_headers(self, token: str) -> dict[str, str]:
        return {
            "Authorization": token,
            "X-APP-Key": self.app_key,
        }

    def create_payment(
        self,
        *,
        amount: Decimal | str,
        merchant_invoice_number: str,
        payer_reference: str = "customer",
        currency: str = "BDT",
        callback_url: str | None = None,
    ) -> dict[str, Any]:
        token = self.grant_token()
        payload = {
            "mode": "0011",
            "payerReference": (payer_reference or "customer")[:100],
            "callbackURL": callback_url or self.callback_url,
            "amount": str(Decimal(str(amount)).quantize(Decimal("0.01"))),
            "currency": currency or "BDT",
            "intent": "sale",
            "merchantInvoiceNumber": merchant_invoice_number[:50],
        }
        _, data = http_request_json(
            "POST",
            f"{self._base}/tokenized/checkout/create",
            headers=self._auth_headers(token),
            json_body=payload,
            timeout=25,
        )
        bkash_url = data.get("bkashURL")
        payment_id = data.get("paymentID")
        from shared.observability.metrics import record_payment_attempt

        if not bkash_url or not payment_id or data.get("statusCode") not in (None, "0000"):
            record_payment_attempt(gateway="bkash_merchant", outcome="failure")
            raise ValueError(
                data.get("statusMessage") or "bKash payment creation failed."
            )
        record_payment_attempt(gateway="bkash_merchant", outcome="success")
        return {
            "gateway_url": bkash_url,
            "payment_id": payment_id,
            "raw": data,
        }

    def execute_payment(self, payment_id: str) -> dict[str, Any]:
        token = self.grant_token()
        try:
            _, data = http_request_json(
                "POST",
                f"{self._base}/tokenized/checkout/execute",
                headers=self._auth_headers(token),
                json_body={"paymentID": payment_id},
                timeout=30,
            )
            return data
        except Exception as exc:
            logger.warning("bKash execute_payment error for %s, falling back to query: %s", payment_id, exc)
            return self.query_payment(payment_id)

    def query_payment(self, payment_id: str) -> dict[str, Any]:
        token = self.grant_token()
        _, data = http_request_json(
            "POST",
            f"{self._base}/tokenized/checkout/payment/status",
            headers=self._auth_headers(token),
            json_body={"paymentID": payment_id},
            timeout=20,
        )
        return data

    # AbstractPaymentGateway interface
    def initiate(self, transaction) -> dict[str, Any]:
        payer_ref = (
            getattr(transaction, "customer_phone", "")
            or getattr(transaction, "customer_email", "")
            or "customer"
        )
        return self.create_payment(
            amount=transaction.amount,
            merchant_invoice_number=transaction.tran_id,
            payer_reference=payer_ref,
            currency="BDT",
        )

    def validate(self, val_id: str) -> dict[str, Any]:
        return self.execute_payment(val_id)

    def test_connection(self) -> dict[str, Any]:
        self.grant_token(force_refresh=True)
        mode = "Sandbox" if self.is_sandbox else "Live"
        return {
            "ok": True,
            "message": f"bKash Merchant ({mode}) token grant succeeded.",
            "checked_at": timezone.now().isoformat(),
        }
