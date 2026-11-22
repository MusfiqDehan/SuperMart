"""Generate POS checkout receipt PDFs."""

from __future__ import annotations

from io import BytesIO
from typing import Any


def render_checkout_receipt_pdf(receipt: dict[str, Any]) -> bytes:
    """Build a printable PDF from a receipt JSON payload."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    left = 50
    y = height - 50

    def draw_line(text: str, *, size: int = 10, bold: bool = False) -> None:
        nonlocal y
        if y < 60:
            pdf.showPage()
            y = height - 50
        font = "Helvetica-Bold" if bold else "Helvetica"
        pdf.setFont(font, size)
        pdf.drawString(left, y, str(text)[:120])
        y -= size + 8

    header = receipt.get("header", {})
    if header.get("text"):
        draw_line(header["text"], size=12, bold=True)

    transaction = receipt.get("transaction", {})
    if transaction.get("ref_number"):
        draw_line(f"Ref: {transaction['ref_number']}", bold=True)
    if transaction.get("date") or transaction.get("time"):
        date_part = transaction.get("date", "")
        time_part = transaction.get("time", "")
        draw_line(f"Date: {date_part}  Time: {time_part}")

    branch = receipt.get("branch", {})
    if branch.get("name"):
        draw_line(branch["name"], bold=True)
    if branch.get("address"):
        draw_line(branch["address"])
    if branch.get("location"):
        draw_line(branch["location"])
    if branch.get("phone"):
        draw_line(f"Tel: {branch['phone']}")

    customer = receipt.get("customer", {})
    if customer:
        draw_line("Customer", size=11, bold=True)
        if customer.get("name"):
            draw_line(customer["name"])
        if customer.get("phone"):
            draw_line(f"Phone: {customer['phone']}")
        if customer.get("email"):
            draw_line(f"Email: {customer['email']}")

    staff = receipt.get("staff", {})
    if staff.get("name"):
        draw_line(f"Cashier: {staff['name']}")

    y -= 4
    draw_line("Items", size=11, bold=True)
    for line in receipt.get("lines", []):
        parts = []
        if "serial" in line:
            parts.append(f"{line['serial']}.")
        if line.get("item"):
            parts.append(line["item"])
        if line.get("quantity"):
            parts.append(f"x{line['quantity']}")
        if line.get("line_total"):
            parts.append(f"= {line['line_total']}")
        draw_line(" ".join(parts))
        if line.get("sku"):
            draw_line(f"  SKU: {line['sku']}")
        if line.get("warranty"):
            w = line["warranty"]
            draw_line(f"  Warranty: {w.get('name', '')}")

    totals = receipt.get("totals", {})
    if totals:
        y -= 4
        draw_line("Totals", size=11, bold=True)
        for key, label in (
            ("subtotal", "Subtotal"),
            ("tax_rate", "Tax Rate"),
            ("tax_amount", "Tax"),
            ("discount_total", "Discount"),
            ("grand_total", "Total"),
        ):
            if key in totals:
                draw_line(f"{label}: {totals[key]}", bold=key == "grand_total")

    payments = receipt.get("payments", [])
    if payments:
        y -= 4
        draw_line("Payments", size=11, bold=True)
        for payment in payments:
            draw_line(f"{payment.get('method', '')}: {payment.get('amount', '')}")

    discounts = receipt.get("discounts", {})
    if discounts:
        y -= 4
        draw_line("Discounts", size=11, bold=True)
        for key, value in discounts.items():
            draw_line(f"{key.replace('_', ' ').title()}: {value}")

    policies = receipt.get("policies", {})
    if policies.get("return_policy"):
        y -= 4
        draw_line("Return Policy", size=11, bold=True)
        for chunk in _wrap_text(policies["return_policy"]):
            draw_line(chunk)

    footer = receipt.get("footer", {})
    if footer.get("text"):
        y -= 8
        draw_line(footer["text"])

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def _wrap_text(text: str, width: int = 90) -> list[str]:
    words = text.split()
    if not words:
        return []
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
