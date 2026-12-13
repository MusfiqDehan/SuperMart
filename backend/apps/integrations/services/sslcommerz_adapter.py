"""SSLCommerz integration adapter & connectivity verifier."""

from __future__ import annotations

from typing import Any

from django.utils import timezone

from apps.billing.services.sslcommerz import LIVE_BASE, SANDBOX_BASE, VALIDATE_API
from apps.integrations.services.http_client import http_request_json


def test_sslcommerz_config(
    *,
    store_id: str,
    store_password: str,
    is_sandbox: bool,
) -> dict[str, Any]:
    """Verify SSLCommerz credentials against the live/sandbox validation API."""
    sid = (store_id or "").strip()
    spw = (store_password or "").strip()
    if not sid:
        raise ValueError("SSLCommerz Store ID is required.")
    if not spw:
        raise ValueError("SSLCommerz Store Password is required.")

    base = SANDBOX_BASE if is_sandbox else LIVE_BASE
    _, data = http_request_json(
        "GET",
        f"{base}/{VALIDATE_API}",
        query={
            "val_id": "SUPERMART_CONN_CHECK",
            "store_id": sid,
            "store_passwd": spw,
            "format": "json",
        },
        timeout=15,
    )
    # SSLCommerz returns "FAILED" with "Store Credential Error" on invalid store_id/passwd,
    # whereas valid credentials return "INVALID_TRANSACTION" for the synthetic val_id.
    reason = str(data.get("failedreason") or data.get("error") or data.get("status") or "")
    if "credential" in reason.lower() or "invalid store" in reason.lower():
        raise ValueError(f"SSLCommerz rejected store credentials: {reason}")

    mode = "Sandbox" if is_sandbox else "Live"
    return {
        "ok": True,
        "message": f"SSLCommerz ({mode}) credentials accepted for store '{sid}'.",
        "checked_at": timezone.now().isoformat(),
    }
