"""JSON receipt formatter for digital display."""

from __future__ import annotations

import json

from apps.configuration.services.printer.constants import FORMATTER_JSON, OUTPUT_DIGITAL
from apps.configuration.services.printer.types import PrinterProfile, RenderedReceipt
from apps.configuration.services.receipt_dto import ReceiptData


class JsonFormatter:
    key = FORMATTER_JSON
    output_channel = OUTPUT_DIGITAL

    def render(self, receipt: ReceiptData, profile: PrinterProfile) -> RenderedReceipt:
        body = json.dumps(receipt.to_dict(), ensure_ascii=False, indent=2).encode(
            "utf-8"
        )
        return RenderedReceipt(
            formatter=self.key,
            output_channel=profile.output_channel or self.output_channel,
            content_type="application/json",
            body=body,
            filename=f"receipt-{receipt.ref_number}.json",
        )
