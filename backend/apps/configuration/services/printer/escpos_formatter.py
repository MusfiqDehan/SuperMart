"""ESC/POS receipt formatter for thermal printers."""

from __future__ import annotations

from apps.configuration.services.printer.constants import (
    FORMATTER_ESC_POS,
    OUTPUT_THERMAL,
)
from apps.configuration.services.printer.types import PrinterProfile, RenderedReceipt
from apps.configuration.services.receipt_dto import ReceiptData

ESC_INIT = b"\x1b\x40"
ESC_ALIGN_CENTER = b"\x1b\x61\x01"
ESC_ALIGN_LEFT = b"\x1b\x61\x00"
ESC_BOLD_ON = b"\x1b\x45\x01"
ESC_BOLD_OFF = b"\x1b\x45\x00"
ESC_CUT = b"\x1d\x56\x00"
LF = b"\n"


def _truncate(text: str, width: int) -> str:
    return str(text)[:width]


def _wrap_line(text: str, width: int) -> list[str]:
    words = str(text).split()
    if not words:
        return [""]
    lines: list[str] = []
    current: list[str] = []
    for word in words:
        candidate = " ".join([*current, word])
        if len(candidate) > width and current:
            lines.append(" ".join(current))
            current = [word]
        else:
            current.append(word)
    if current:
        lines.append(" ".join(current))
    return lines


class EscPosFormatter:
    key = FORMATTER_ESC_POS
    output_channel = OUTPUT_THERMAL

    def render(self, receipt: ReceiptData, profile: PrinterProfile) -> RenderedReceipt:
        width = profile.chars_per_line
        chunks: list[bytes] = [ESC_INIT, ESC_ALIGN_LEFT]

        header_text = receipt.header.get("text", "")
        if header_text:
            chunks.extend([ESC_ALIGN_CENTER, ESC_BOLD_ON])
            chunks.append(
                _truncate(header_text, width).encode("utf-8", errors="replace")
            )
            chunks.extend([LF, ESC_BOLD_OFF, ESC_ALIGN_LEFT])

        transaction = receipt.transaction
        if transaction.get("ref_number"):
            chunks.append(
                f"Ref: {transaction['ref_number']}".encode("utf-8", errors="replace")
            )
            chunks.append(LF)
        if transaction.get("date") or transaction.get("time"):
            chunks.append(
                f"Date: {transaction.get('date', '')}  Time: {transaction.get('time', '')}".encode(
                    "utf-8", errors="replace"
                )
            )
            chunks.append(LF)

        branch = receipt.branch
        if branch.get("name"):
            chunks.extend([ESC_BOLD_ON])
            chunks.append(
                _truncate(branch["name"], width).encode("utf-8", errors="replace")
            )
            chunks.extend([LF, ESC_BOLD_OFF])
        if branch.get("address"):
            for line in _wrap_line(branch["address"], width):
                chunks.append(line.encode("utf-8", errors="replace"))
                chunks.append(LF)

        if receipt.customer:
            chunks.append(b"Customer:")
            chunks.append(LF)
            if receipt.customer.get("name"):
                chunks.append(
                    _truncate(receipt.customer["name"], width).encode(
                        "utf-8", errors="replace"
                    )
                )
                chunks.append(LF)

        if receipt.staff.get("name"):
            chunks.append(
                f"Cashier: {receipt.staff['name']}".encode("utf-8", errors="replace")
            )
            chunks.append(LF)

        chunks.append(b"-" * min(width, 42))
        chunks.append(LF)
        for receipt_line in receipt.lines:
            parts = []
            if "serial" in receipt_line:
                parts.append(f"{receipt_line['serial']}.")
            if receipt_line.get("item"):
                parts.append(receipt_line["item"])
            if receipt_line.get("quantity"):
                parts.append(f"x{receipt_line['quantity']}")
            chunks.append(
                _truncate(" ".join(parts), width).encode("utf-8", errors="replace")
            )
            chunks.append(LF)
            if receipt_line.get("line_total"):
                chunks.append(
                    f"  Total: {receipt_line['line_total']}".encode(
                        "utf-8", errors="replace"
                    )
                )
                chunks.append(LF)

        totals = receipt.totals
        if totals:
            chunks.append(b"-" * min(width, 42))
            chunks.append(LF)
            for key, label in (
                ("subtotal", "Subtotal"),
                ("tax_amount", "Tax"),
                ("discount_total", "Discount"),
                ("grand_total", "TOTAL"),
            ):
                if key in totals:
                    chunks.append(
                        f"{label}: {totals[key]}".encode("utf-8", errors="replace")
                    )
                    chunks.append(LF)

        for payment in receipt.payments:
            chunks.append(
                f"{payment.get('method', '')}: {payment.get('amount', '')}".encode(
                    "utf-8", errors="replace"
                )
            )
            chunks.append(LF)

        policies = receipt.policies
        if policies.get("return_policy"):
            chunks.append(LF)
            chunks.append(b"Return Policy:")
            chunks.append(LF)
            for line in _wrap_line(policies["return_policy"], width):
                chunks.append(line.encode("utf-8", errors="replace"))
                chunks.append(LF)

        footer_text = receipt.footer.get("text", "")
        if footer_text:
            chunks.append(LF)
            for line in _wrap_line(footer_text, width):
                chunks.append(line.encode("utf-8", errors="replace"))
                chunks.append(LF)

        chunks.extend([LF, LF, ESC_CUT])
        body = b"".join(chunks)
        return RenderedReceipt(
            formatter=self.key,
            output_channel=profile.output_channel or self.output_channel,
            content_type="application/octet-stream",
            body=body,
            filename=f"receipt-{receipt.ref_number}.escpos",
        )
