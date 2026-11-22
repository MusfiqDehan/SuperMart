"""Printer profile and rendered output types."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class PrinterProfile:
    output_channel: str
    formatter: str
    paper_profile: str = "thermal_80mm"
    settings: dict[str, Any] | None = None

    @property
    def chars_per_line(self) -> int:
        defaults = {
            "thermal_58mm": 32,
            "thermal_80mm": 42,
            "a4": 80,
        }
        if self.settings and "chars_per_line" in self.settings:
            return int(self.settings["chars_per_line"])
        return defaults.get(self.paper_profile, 42)


@dataclass(frozen=True)
class RenderedReceipt:
    formatter: str
    output_channel: str
    content_type: str
    body: bytes
    filename: str = ""

    @property
    def is_text(self) -> bool:
        return (
            self.content_type.startswith("text/")
            or self.content_type == "application/json"
        )
