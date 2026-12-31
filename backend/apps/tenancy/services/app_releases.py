"""Validation and normalization for per-tenant native app release URLs."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

ALLOWED_SURFACES = ("storefront", "workspace")
ALLOWED_URL_KEYS = (
    "windows",
    "macos",
    "linux_deb",
    "linux_appimage",
    "android_apk",
    "ios_url",
)
ALLOWED_SURFACE_KEYS = ("version", *ALLOWED_URL_KEYS)
MAX_URL_LENGTH = 512
MAX_VERSION_LENGTH = 40


def _validate_https_url(raw: Any, field_label: str) -> str:
    if raw is None:
        return ""
    if not isinstance(raw, str):
        raise ValueError(f"{field_label} must be a URL string.")
    cleaned = raw.strip()
    if not cleaned:
        return ""
    if len(cleaned) > MAX_URL_LENGTH:
        raise ValueError(f"{field_label} exceeds {MAX_URL_LENGTH} characters.")
    parsed = urlparse(cleaned)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError(f"{field_label} must be a valid https:// URL.")
    return cleaned


def normalize_app_releases(raw: Any) -> dict[str, dict[str, str]]:
    """Validate and normalize Tenant.app_releases payload."""
    if raw is None or raw == {}:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("app_releases must be a JSON object keyed by surface.")

    unknown_surfaces = set(raw.keys()) - set(ALLOWED_SURFACES)
    if unknown_surfaces:
        raise ValueError(
            f"Unsupported app_releases surface(s): {', '.join(sorted(unknown_surfaces))}."
        )

    normalized: dict[str, dict[str, str]] = {}
    for surface in ALLOWED_SURFACES:
        entry = raw.get(surface)
        if not entry:
            continue
        if not isinstance(entry, dict):
            raise ValueError(f"app_releases.{surface} must be an object.")
        unknown_keys = set(entry.keys()) - set(ALLOWED_SURFACE_KEYS)
        if unknown_keys:
            raise ValueError(
                f"Unsupported key(s) in app_releases.{surface}: "
                f"{', '.join(sorted(unknown_keys))}."
            )

        clean_surface: dict[str, str] = {}
        raw_version = entry.get("version")
        if raw_version is not None:
            if not isinstance(raw_version, str):
                raise ValueError(f"app_releases.{surface}.version must be a string.")
            ver = raw_version.strip()
            if len(ver) > MAX_VERSION_LENGTH:
                raise ValueError(
                    f"app_releases.{surface}.version exceeds {MAX_VERSION_LENGTH} characters."
                )
            if ver:
                clean_surface["version"] = ver

        for key in ALLOWED_URL_KEYS:
            if key in entry:
                url = _validate_https_url(entry.get(key), f"app_releases.{surface}.{key}")
                if url:
                    clean_surface[key] = url

        if clean_surface:
            normalized[surface] = clean_surface

    return normalized
