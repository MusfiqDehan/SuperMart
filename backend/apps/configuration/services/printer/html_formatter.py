"""HTML receipt formatter for email and browser preview."""

from __future__ import annotations

import html

from apps.configuration.services.printer.constants import FORMATTER_HTML, OUTPUT_EMAIL
from apps.configuration.services.printer.types import PrinterProfile, RenderedReceipt
from apps.configuration.services.receipt_dto import ReceiptData


class HtmlFormatter:
    key = FORMATTER_HTML
    output_channel = OUTPUT_EMAIL

    def render(self, receipt: ReceiptData, profile: PrinterProfile) -> RenderedReceipt:
        parts: list[str] = [
            "<!DOCTYPE html><html><head><meta charset='utf-8'>",
            "<title>Receipt ",
            html.escape(receipt.ref_number),
            "</title>",
            "<style>body{font-family:sans-serif;max-width:480px;margin:0 auto;padding:16px}",
            "table{width:100%;border-collapse:collapse}td,th{padding:4px 8px;text-align:left}",
            "th{border-bottom:1px solid #ccc}.total{font-weight:bold}</style></head><body>",
        ]

        header_text = receipt.header.get("text", "")
        if header_text:
            parts.append(f"<h2>{html.escape(header_text)}</h2>")

        store = receipt.store
        if store.get("name"):
            parts.append(f"<h1>{html.escape(store['name'])}</h1>")

        transaction = receipt.transaction
        if transaction:
            parts.append("<p>")
            if transaction.get("ref_number"):
                parts.append(
                    f"<strong>Ref:</strong> {html.escape(transaction['ref_number'])}<br>"
                )
            if transaction.get("date") or transaction.get("time"):
                parts.append(
                    f"<strong>Date:</strong> {html.escape(transaction.get('date', ''))} "
                    f"<strong>Time:</strong> {html.escape(transaction.get('time', ''))}"
                )
            parts.append("</p>")

        branch = receipt.branch
        if branch:
            parts.append("<p>")
            if branch.get("name"):
                parts.append(f"<strong>{html.escape(branch['name'])}</strong><br>")
            if branch.get("address"):
                parts.append(f"{html.escape(branch['address'])}<br>")
            if branch.get("phone"):
                parts.append(f"Tel: {html.escape(branch['phone'])}")
            parts.append("</p>")

        if receipt.customer:
            parts.append("<p><strong>Customer:</strong> ")
            parts.append(html.escape(receipt.customer.get("name", "")))
            if receipt.customer.get("email"):
                parts.append(f" &lt;{html.escape(receipt.customer['email'])}&gt;")
            parts.append("</p>")

        if receipt.staff.get("name"):
            parts.append(
                f"<p><strong>Cashier:</strong> {html.escape(receipt.staff['name'])}</p>"
            )

        if receipt.lines:
            parts.append(
                "<table><thead><tr><th>#</th><th>Item</th><th>Qty</th><th>Total</th></tr></thead><tbody>"
            )
            for line in receipt.lines:
                parts.append("<tr>")
                parts.append(f"<td>{html.escape(str(line.get('serial', '')))}</td>")
                parts.append(f"<td>{html.escape(line.get('item', ''))}</td>")
                parts.append(f"<td>{html.escape(str(line.get('quantity', '')))}</td>")
                parts.append(f"<td>{html.escape(str(line.get('line_total', '')))}</td>")
                parts.append("</tr>")
            parts.append("</tbody></table>")

        totals = receipt.totals
        if totals:
            parts.append("<table>")
            for key, label in (
                ("subtotal", "Subtotal"),
                ("tax_amount", "Tax"),
                ("discount_total", "Discount"),
                ("grand_total", "Grand Total"),
            ):
                if key in totals:
                    css = " class='total'" if key == "grand_total" else ""
                    parts.append(
                        f"<tr><td{css}>{label}</td><td{css}>{html.escape(str(totals[key]))}</td></tr>"
                    )
            parts.append("</table>")

        if receipt.payments:
            parts.append("<p><strong>Payments</strong><br>")
            for payment in receipt.payments:
                parts.append(
                    f"{html.escape(payment.get('method', ''))}: "
                    f"{html.escape(str(payment.get('amount', '')))}<br>"
                )
            parts.append("</p>")

        if receipt.loyalty:
            parts.append("<p><strong>Loyalty</strong><br>")
            if "points_earned" in receipt.loyalty:
                parts.append(
                    f"Points earned: {html.escape(str(receipt.loyalty['points_earned']))}<br>"
                )
            if "points_balance" in receipt.loyalty:
                parts.append(
                    f"Points balance: {html.escape(str(receipt.loyalty['points_balance']))}<br>"
                )
            parts.append("</p>")

        policies = receipt.policies
        if policies.get("return_policy"):
            parts.append(
                f"<p><strong>Return Policy</strong><br>{html.escape(policies['return_policy'])}</p>"
            )

        footer_text = receipt.footer.get("text", "")
        if footer_text:
            parts.append(f"<p><em>{html.escape(footer_text)}</em></p>")

        parts.append("</body></html>")
        body = "".join(parts).encode("utf-8")
        return RenderedReceipt(
            formatter=self.key,
            output_channel=profile.output_channel or self.output_channel,
            content_type="text/html; charset=utf-8",
            body=body,
            filename=f"receipt-{receipt.ref_number}.html",
        )
