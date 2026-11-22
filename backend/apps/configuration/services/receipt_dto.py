"""Canonical receipt data transfer object — formatter-agnostic."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class ReceiptData:
    """DTO produced by ReceiptBuilder; consumed by PrinterService formatters."""

    sale_id: str
    ref_number: str
    enabled_fields: dict[str, bool]
    store: dict[str, Any] = field(default_factory=dict)
    header: dict[str, Any] = field(default_factory=dict)
    footer: dict[str, Any] = field(default_factory=dict)
    transaction: dict[str, Any] = field(default_factory=dict)
    branch: dict[str, Any] = field(default_factory=dict)
    warehouse: dict[str, Any] = field(default_factory=dict)
    customer: dict[str, Any] = field(default_factory=dict)
    staff: dict[str, Any] = field(default_factory=dict)
    lines: list[dict[str, Any]] = field(default_factory=list)
    totals: dict[str, Any] = field(default_factory=dict)
    payments: list[dict[str, Any]] = field(default_factory=list)
    discounts: dict[str, Any] = field(default_factory=dict)
    loyalty: dict[str, Any] = field(default_factory=dict)
    policies: dict[str, Any] = field(default_factory=dict)
    barcode: dict[str, Any] = field(default_factory=dict)
    qr_codes: list[dict[str, Any]] = field(default_factory=list)
    receipt_qr: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["format"] = "json"
        return {
            key: value for key, value in data.items() if value not in (None, [], {})
        }
