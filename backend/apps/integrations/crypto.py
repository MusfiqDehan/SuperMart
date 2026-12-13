"""Fernet encryption and masking helpers for third-party integration credentials."""

from __future__ import annotations

import base64
import json
import logging
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings

logger = logging.getLogger(__name__)

_HKDF_SALT = b"supermart-integrations-secrets-v1"
_HKDF_INFO = b"fernet-credential-key"


def _get_fernet() -> Fernet:
    raw_material = (
        getattr(settings, "INTEGRATION_ENCRYPTION_KEY", "") or settings.SECRET_KEY
    ).encode("utf-8")
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=_HKDF_SALT,
        info=_HKDF_INFO,
    )
    derived = base64.urlsafe_b64encode(hkdf.derive(raw_material))
    return Fernet(derived)


def encrypt_secrets(secrets_dict: dict[str, Any]) -> str:
    """Encrypt a dict of secret key/values into a Fernet token string."""
    cleaned = {
        str(k): str(v)
        for k, v in (secrets_dict or {}).items()
        if v is not None and str(v) != ""
    }
    if not cleaned:
        return ""
    payload = json.dumps(cleaned, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return _get_fernet().encrypt(payload).decode("ascii")


def decrypt_secrets(ciphertext: str) -> dict[str, str]:
    """Decrypt a Fernet ciphertext back into a dict. Returns {} on empty/invalid token."""
    if not ciphertext:
        return {}
    try:
        raw = _get_fernet().decrypt(ciphertext.encode("ascii"))
        parsed = json.loads(raw.decode("utf-8"))
        if isinstance(parsed, dict):
            return {str(k): str(v) for k, v in parsed.items() if v is not None}
    except (InvalidToken, ValueError, TypeError) as exc:
        logger.warning("Failed to decrypt integration secrets: %s", exc.__class__.__name__)
    return {}


def mask_secret(value: str | None) -> str:
    """Return a masked display hint without exposing raw secret bytes."""
    text = str(value or "")
    if not text:
        return ""
    if len(text) >= 8:
        return f"••••••••{text[-4:]}"
    return "••••••••"


def build_masked_secret_summary(secrets_dict: dict[str, str]) -> dict[str, str]:
    """Build {field_name: masked_hint} for API responses."""
    return {k: mask_secret(v) for k, v in (secrets_dict or {}).items() if v}


def merge_secret_updates(
    existing: dict[str, str],
    incoming: dict[str, Any] | None,
    *,
    allowed_keys: set[str] | None = None,
    clear_keys: set[str] | None = None,
) -> dict[str, str]:
    """Merge incoming secret fields while preserving existing secrets for blank values."""
    merged = dict(existing or {})
    for key in clear_keys or set():
        merged.pop(key, None)
    for key, raw_val in (incoming or {}).items():
        if allowed_keys is not None and key not in allowed_keys:
            continue
        if raw_val is None:
            continue
        val = str(raw_val).strip()
        # Blank or masked placeholder keeps existing value untouched
        if not val or val.startswith("••••"):
            continue
        merged[key] = val
    return merged
