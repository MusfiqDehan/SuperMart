"""PDF receipt formatter for A4 printers."""

from __future__ import annotations

from apps.configuration.services.printer.constants import FORMATTER_PDF, OUTPUT_A4
from apps.configuration.services.printer.types import PrinterProfile, RenderedReceipt
from apps.configuration.services.receipt_dto import ReceiptData
from apps.configuration.services.receipt_pdf import render_checkout_receipt_pdf


class PdfFormatter:
    key = FORMATTER_PDF
    output_channel = OUTPUT_A4

    def render(self, receipt: ReceiptData, profile: PrinterProfile) -> RenderedReceipt:
        body = render_checkout_receipt_pdf(receipt.to_dict())
        return RenderedReceipt(
            formatter=self.key,
            output_channel=profile.output_channel or self.output_channel,
            content_type="application/pdf",
            body=body,
            filename=f"receipt-{receipt.ref_number}.pdf",
        )
