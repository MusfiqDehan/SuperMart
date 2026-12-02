"""Canonical brand colors shared by tenant branding and platform settings."""

import re

from django.core.validators import RegexValidator

DEFAULT_PRIMARY_COLOR = "#7C3AED"
DEFAULT_SECONDARY_COLOR = "#1E1B4B"
LEGACY_DEFAULT_PRIMARY_COLOR = "#0AC79E"
LEGACY_DEFAULT_SECONDARY_COLOR = "#212B36"
HEX_COLOR_PATTERN = r"^#[0-9A-Fa-f]{6}$"
HEX_COLOR_RE = re.compile(HEX_COLOR_PATTERN)

hex_color_validator = RegexValidator(
    regex=HEX_COLOR_PATTERN,
    message="Enter a hex color like #7C3AED.",
)


def normalize_hex_color(value: str) -> str:
    """Return an uppercase #RRGGBB string or raise ValueError."""
    candidate = (value or "").strip()
    if not HEX_COLOR_RE.match(candidate):
        raise ValueError("Enter a hex color like #7C3AED.")
    return candidate.upper()
