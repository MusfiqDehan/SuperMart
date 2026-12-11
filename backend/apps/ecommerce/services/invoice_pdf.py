"""Generate printable PDF invoices for e-commerce orders using ReportLab."""

from __future__ import annotations

from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from apps.ecommerce.models import EcommerceOrder


def build_ecommerce_invoice_pdf(order: EcommerceOrder, *, store_name: str = "SuperMart Store") -> bytes:
    buf = BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 25 * mm

    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(20 * mm, y, store_name)
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawRightString(width - 20 * mm, y, f"INVOICE #{order.order_number}")
    y -= 8 * mm

    pdf.setFont("Helvetica", 9)
    pdf.drawString(20 * mm, y, f"Status: {order.status.upper()}  |  Payment: {order.payment_method.upper()}")
    pdf.drawRightString(
        width - 20 * mm,
        y,
        f"Date: {order.created_at.strftime('%Y-%m-%d %H:%M UTC')}",
    )
    y -= 10 * mm

    shipping = order.shipping_snapshot or {}
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(20 * mm, y, "Bill / Ship To:")
    y -= 5 * mm
    pdf.setFont("Helvetica", 9)
    for line in [
        shipping.get("full_name") or order.email,
        order.email,
        order.phone,
        " ".join(filter(None, [shipping.get("line1"), shipping.get("line2")])),
        ", ".join(
            filter(
                None,
                [shipping.get("city"), shipping.get("region"), shipping.get("postal_code"), shipping.get("country")],
            )
        ),
    ]:
        if line:
            pdf.drawString(20 * mm, y, str(line)[:90])
            y -= 4.5 * mm

    y -= 5 * mm
    pdf.line(20 * mm, y, width - 20 * mm, y)
    y -= 6 * mm
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(20 * mm, y, "Item")
    pdf.drawString(110 * mm, y, "SKU")
    pdf.drawRightString(145 * mm, y, "Qty")
    pdf.drawRightString(168 * mm, y, "Unit")
    pdf.drawRightString(width - 20 * mm, y, "Total")
    y -= 4 * mm
    pdf.line(20 * mm, y, width - 20 * mm, y)
    y -= 6 * mm

    pdf.setFont("Helvetica", 9)
    for line in order.lines.all():
        if y < 40 * mm:
            pdf.showPage()
            y = height - 25 * mm
            pdf.setFont("Helvetica", 9)
        pdf.drawString(20 * mm, y, str(line.name)[:45])
        pdf.drawString(110 * mm, y, str(line.sku)[:18])
        pdf.drawRightString(145 * mm, y, str(line.quantity))
        pdf.drawRightString(168 * mm, y, f"{order.currency} {line.unit_price}")
        pdf.drawRightString(width - 20 * mm, y, f"{order.currency} {line.line_total}")
        y -= 5.5 * mm

    y -= 4 * mm
    pdf.line(120 * mm, y, width - 20 * mm, y)
    y -= 6 * mm
    totals = [
        ("Subtotal", f"{order.currency} {order.subtotal}"),
    ]
    if order.discount_total and order.discount_total > 0:
        totals.append((f"Discount ({order.coupon_code})", f"-{order.currency} {order.discount_total}"))
    totals.extend(
        [
            ("Tax", f"{order.currency} {order.tax_total}"),
            (order.shipping_method_name or "Delivery", f"{order.currency} {order.delivery_fee}"),
            ("Grand Total", f"{order.currency} {order.grand_total}"),
        ]
    )
    for label, val in totals:
        is_grand = label == "Grand Total"
        pdf.setFont("Helvetica-Bold" if is_grand else "Helvetica", 10 if is_grand else 9)
        pdf.drawString(120 * mm, y, label)
        pdf.drawRightString(width - 20 * mm, y, val)
        y -= 5.5 * mm

    pdf.showPage()
    pdf.save()
    return buf.getvalue()
