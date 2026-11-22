"""Build ReceiptData DTO from completed sales."""

from __future__ import annotations

import base64
import json
from decimal import Decimal
from typing import Any

from django.db import connection
from django.utils import timezone

from apps.branch.models import Branch
from apps.configuration.services.receipt_dto import ReceiptData
from apps.inventory.models import (
    LoyaltyAccount,
    POSBranchConfig,
    POSConfig,
    Sale,
    SaleDiscount,
    Warehouse,
)
from apps.inventory.services.barcode import BarcodeImageService, QRCodeImageService
from shared.services.asset_attachment import serialize_asset_summary


def format_receipt_time(local_dt) -> str:
    """Format sale timestamp for receipts in 12-hour AM/PM."""
    hour = local_dt.strftime("%I").lstrip("0") or "12"
    return f"{hour}:{local_dt.strftime('%M:%S')} {local_dt.strftime('%p')}"


class ReceiptBuilder:
    @classmethod
    def _is_enabled(cls, config: dict[str, Any], field_key: str) -> bool:
        return bool(config.get("enabled_fields", {}).get(field_key, False))

    @classmethod
    def _warehouse_enabled(cls, config: dict[str, Any]) -> bool:
        return any(
            cls._is_enabled(config, key)
            for key in ("warehouse_name", "warehouse_code", "warehouse_address")
        )

    @classmethod
    def _resolve_warehouse(cls) -> Warehouse | None:
        return (
            Warehouse.objects.filter(is_central=True).first()
            or Warehouse.objects.order_by("name").first()
        )

    @classmethod
    def _build_store_data(cls, config: dict[str, Any]) -> dict[str, Any]:
        tenant = getattr(connection, "tenant", None)
        if tenant is None:
            return {}
        store: dict[str, Any] = {}
        if cls._is_enabled(config, "store_name"):
            store["name"] = tenant.name
        if cls._is_enabled(config, "store_code"):
            store["code"] = tenant.code
        if cls._is_enabled(config, "store_email") and tenant.billing_email:
            store["email"] = tenant.billing_email
        if cls._is_enabled(config, "store_logo"):
            logo = serialize_asset_summary(tenant.get_company_logo_asset())
            if logo:
                store["logo"] = logo
        return store

    @classmethod
    def _effective_tax_rate(cls, branch: Branch) -> Decimal | None:
        pos_config = POSConfig.objects.first()
        if pos_config is None:
            return None
        override = POSBranchConfig.objects.filter(branch=branch).first()
        tax_enabled = pos_config.tax_enabled
        if override is not None and override.tax_enabled is not None:
            tax_enabled = override.tax_enabled
        if not tax_enabled:
            return None
        rate = pos_config.tax_rate
        if override is not None and override.tax_rate is not None:
            rate = override.tax_rate
        return rate

    @classmethod
    def _format_decimal(cls, value: Decimal | int | float | str | None) -> str:
        if value is None:
            return "0"
        text = str(value)
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        return text or "0"

    @classmethod
    def _discount_amount_by_type(cls, sale: Sale, discount_type: str) -> str | None:
        total = sum(
            d.amount for d in sale.discounts.all() if d.discount_type == discount_type
        )
        if total <= 0:
            return None
        return cls._format_decimal(total)

    @classmethod
    def _estimate_loyalty_points_earned(cls, sale: Sale) -> int | None:
        if sale.customer_id is None:
            return None
        pos_config = POSConfig.objects.first()
        if pos_config is None:
            return None
        override = POSBranchConfig.objects.filter(branch=sale.branch).first()
        rate = pos_config.points_per_currency_unit
        min_subtotal = pos_config.min_subtotal_to_earn_points
        if override is not None:
            if override.points_per_currency_unit is not None:
                rate = override.points_per_currency_unit
            if override.min_subtotal_to_earn_points is not None:
                min_subtotal = override.min_subtotal_to_earn_points
        if sale.subtotal < min_subtotal or rate <= 0:
            return 0
        return int(sale.subtotal * rate)

    @classmethod
    def _loyalty_balance(cls, sale: Sale) -> int | None:
        if sale.customer_id is None:
            return None
        account = LoyaltyAccount.objects.filter(customer_id=sale.customer_id).first()
        if account is None:
            return 0
        return account.points_balance

    @classmethod
    def _build_qr_payload(cls, product) -> str:
        payload = {
            "product_id": str(product.id),
            "name": product.name,
            "sku": product.sku,
            "barcode": product.barcode or "",
        }
        return json.dumps(payload, separators=(",", ":"))

    @classmethod
    def _build_receipt_qr_payload(cls, sale: Sale) -> str:
        payload = {
            "sale_id": str(sale.id),
            "ref_number": sale.ref_number,
            "total": cls._format_decimal(sale.total),
            "branch_id": str(sale.branch_id),
        }
        return json.dumps(payload, separators=(",", ":"))

    @classmethod
    def build(cls, sale: Sale, *, config: dict[str, Any]) -> ReceiptData:
        sale = (
            Sale.objects.select_related("branch", "customer", "cashier")
            .prefetch_related(
                "lines__product__warranty",
                "lines__variant",
                "lines__product_package",
                "payments",
                "discounts",
            )
            .get(pk=sale.pk)
        )

        enabled = config["enabled_fields"]
        local_dt = timezone.localtime(sale.created_at)

        store_data = cls._build_store_data(config)

        header: dict[str, Any] = {}
        if config.get("header_text"):
            header["text"] = config["header_text"]

        transaction: dict[str, Any] = {}
        if cls._is_enabled(config, "ref_number"):
            transaction["ref_number"] = sale.ref_number
        if cls._is_enabled(config, "transaction_date"):
            transaction["date"] = local_dt.strftime("%Y-%m-%d")
        if cls._is_enabled(config, "transaction_time"):
            transaction["time"] = format_receipt_time(local_dt)
        if cls._is_enabled(config, "notes") and sale.notes:
            transaction["notes"] = sale.notes

        branch_data: dict[str, Any] = {}
        branch = sale.branch
        if cls._is_enabled(config, "branch_name"):
            branch_data["name"] = branch.name
        if cls._is_enabled(config, "branch_code"):
            branch_data["code"] = branch.code
        if cls._is_enabled(config, "branch_address") and branch.address:
            branch_data["address"] = branch.address
        if cls._is_enabled(config, "branch_location") and branch.location:
            branch_data["location"] = branch.location
        if cls._is_enabled(config, "branch_phone") and branch.phone_number:
            branch_data["phone"] = branch.phone_number

        warehouse_data: dict[str, Any] = {}
        if cls._warehouse_enabled(config):
            warehouse = cls._resolve_warehouse()
            if warehouse is not None:
                if cls._is_enabled(config, "warehouse_name"):
                    warehouse_data["name"] = warehouse.name
                if cls._is_enabled(config, "warehouse_code"):
                    warehouse_data["code"] = warehouse.code
                if cls._is_enabled(config, "warehouse_address") and warehouse.address:
                    warehouse_data["address"] = warehouse.address

        customer_data: dict[str, Any] = {}
        if sale.customer:
            if cls._is_enabled(config, "customer_name"):
                customer_data["name"] = sale.customer.name
            if cls._is_enabled(config, "customer_phone") and sale.customer.phone:
                customer_data["phone"] = sale.customer.phone
            if cls._is_enabled(config, "customer_email") and sale.customer.email:
                customer_data["email"] = sale.customer.email

        staff_data: dict[str, Any] = {}
        if sale.cashier:
            if cls._is_enabled(config, "cashier_name"):
                staff_data["name"] = getattr(sale.cashier, "full_name", "") or str(
                    sale.cashier
                )
            if cls._is_enabled(config, "cashier_id"):
                staff_data["id"] = str(sale.cashier_id)

        lines: list[dict[str, Any]] = []
        qr_codes: list[dict[str, Any]] = []
        warranties_seen: set[str] = set()

        for index, line in enumerate(sale.lines.all(), start=1):
            line_entry: dict[str, Any] = {}
            product = line.product
            if cls._is_enabled(config, "line_serial"):
                line_entry["serial"] = index
            if cls._is_enabled(config, "product_name"):
                line_entry["item"] = product.name
            if cls._is_enabled(config, "product_sku"):
                line_entry["sku"] = product.sku
            if cls._is_enabled(config, "product_barcode") and product.barcode:
                line_entry["barcode"] = product.barcode
            if cls._is_enabled(config, "quantity"):
                line_entry["quantity"] = cls._format_decimal(line.quantity)
            if cls._is_enabled(config, "unit_price"):
                line_entry["unit_price"] = cls._format_decimal(line.unit_price)
            if cls._is_enabled(config, "line_discount") and line.discount > 0:
                line_entry["discount"] = cls._format_decimal(line.discount)
            if cls._is_enabled(config, "line_total"):
                line_entry["line_total"] = cls._format_decimal(line.line_total)
            if cls._is_enabled(config, "warranty") and product.warranty_id:
                warranty = product.warranty
                line_entry["warranty"] = {
                    "name": warranty.name,
                    "duration_days": warranty.duration_days,
                    "description": warranty.description,
                }
                warranties_seen.add(warranty.name)
            if line_entry:
                lines.append(line_entry)

            if cls._is_enabled(config, "product_qr_code"):
                qr_payload = cls._build_qr_payload(product)
                png_bytes = QRCodeImageService.render_png(payload=qr_payload)
                qr_codes.append(
                    {
                        "line_index": index,
                        "payload": qr_payload,
                        "image_base64": base64.b64encode(png_bytes).decode("ascii"),
                    }
                )

        totals: dict[str, Any] = {}
        if cls._is_enabled(config, "subtotal"):
            totals["subtotal"] = cls._format_decimal(sale.subtotal)
        tax_rate = cls._effective_tax_rate(sale.branch)
        if cls._is_enabled(config, "tax_rate") and tax_rate is not None:
            totals["tax_rate"] = cls._format_decimal(tax_rate)
        if cls._is_enabled(config, "tax_amount"):
            totals["tax_amount"] = cls._format_decimal(sale.tax)
        if cls._is_enabled(config, "discount_total"):
            totals["discount_total"] = cls._format_decimal(sale.discount)
        if cls._is_enabled(config, "grand_total"):
            totals["grand_total"] = cls._format_decimal(sale.total)

        payments: list[dict[str, Any]] = []
        for payment in sale.payments.all():
            entry: dict[str, Any] = {}
            if cls._is_enabled(config, "payment_methods"):
                entry["method"] = payment.method
                entry["amount"] = cls._format_decimal(payment.amount)
            if cls._is_enabled(config, "payment_references") and payment.reference:
                entry["reference"] = payment.reference
            if entry:
                payments.append(entry)

        discounts: dict[str, Any] = {}
        if cls._is_enabled(config, "loyalty_discount"):
            amount = cls._discount_amount_by_type(sale, SaleDiscount.TYPE_LOYALTY)
            if amount is not None:
                discounts["loyalty"] = amount
        if cls._is_enabled(config, "coupon_discount"):
            amount = cls._discount_amount_by_type(sale, SaleDiscount.TYPE_COUPON)
            if amount is not None:
                discounts["coupon"] = amount
        if cls._is_enabled(config, "voucher_discount"):
            amount = cls._discount_amount_by_type(sale, SaleDiscount.TYPE_VOUCHER)
            if amount is not None:
                discounts["voucher"] = amount
        if cls._is_enabled(config, "promotion_discount"):
            amount = cls._discount_amount_by_type(sale, SaleDiscount.TYPE_PROMOTION)
            if amount is not None:
                discounts["promotion"] = amount

        loyalty: dict[str, Any] = {}
        if cls._is_enabled(config, "loyalty_points_earned"):
            points = cls._estimate_loyalty_points_earned(sale)
            if points is not None:
                loyalty["points_earned"] = points
        if cls._is_enabled(config, "loyalty_points_balance"):
            balance = cls._loyalty_balance(sale)
            if balance is not None:
                loyalty["points_balance"] = balance

        policies: dict[str, Any] = {}
        if cls._is_enabled(config, "return_policy") and config.get(
            "return_policy_text"
        ):
            policies["return_policy"] = config["return_policy_text"]
        if cls._is_enabled(config, "warranty_policy") and warranties_seen:
            policies["warranty_policy"] = sorted(warranties_seen)

        footer: dict[str, Any] = {}
        if cls._is_enabled(config, "footer") and config.get("footer_text"):
            footer["text"] = config["footer_text"]

        barcode: dict[str, Any] = {}
        if cls._is_enabled(config, "receipt_barcode"):
            png_bytes = BarcodeImageService.render_png(code=sale.ref_number)
            barcode["value"] = sale.ref_number
            barcode["image_base64"] = base64.b64encode(png_bytes).decode("ascii")

        receipt_qr: dict[str, Any] = {}
        if cls._is_enabled(config, "receipt_qr_code"):
            qr_payload = cls._build_receipt_qr_payload(sale)
            png_bytes = QRCodeImageService.render_png(payload=qr_payload)
            receipt_qr["payload"] = qr_payload
            receipt_qr["image_base64"] = base64.b64encode(png_bytes).decode("ascii")

        return ReceiptData(
            sale_id=str(sale.id),
            ref_number=sale.ref_number,
            enabled_fields=enabled,
            store=store_data,
            header=header,
            footer=footer,
            transaction=transaction,
            branch=branch_data,
            warehouse=warehouse_data,
            customer=customer_data,
            staff=staff_data,
            lines=lines,
            totals=totals,
            payments=payments,
            discounts=discounts,
            loyalty=loyalty,
            policies=policies,
            barcode=barcode,
            qr_codes=qr_codes,
            receipt_qr=receipt_qr,
        )
