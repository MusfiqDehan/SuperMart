"""POS checkout receipt configuration and orchestration facade."""

from __future__ import annotations

from typing import Any

from apps.branch.models import Branch
from apps.configuration.models import (
    POSCheckoutReceiptBranchConfig,
    POSCheckoutReceiptConfig,
    POSReceiptPrinterDevice,
)
from apps.configuration.constants import DEFAULT_ENABLED_OUTPUTS, RECEIPT_OUTPUT_CATALOG
from apps.configuration.services.printer import PrinterService
from apps.configuration.services.printer.constants import FORMATTER_JSON, OUTPUT_DIGITAL
from apps.configuration.services.receipt_builder import ReceiptBuilder
from apps.configuration.services.receipt_dto import ReceiptData
from apps.inventory.models import Sale

RECEIPT_FIELD_CATALOG: list[dict[str, Any]] = [
    {"key": "store_name", "label": "Store Name", "group": "store", "default": True},
    {"key": "store_code", "label": "Store Code", "group": "store", "default": False},
    {"key": "store_logo", "label": "Store Logo", "group": "store", "default": True},
    {"key": "store_email", "label": "Store Email", "group": "store", "default": False},
    {"key": "line_serial", "label": "Serial No.", "group": "products", "default": True},
    {"key": "product_name", "label": "Item Name", "group": "products", "default": True},
    {"key": "product_sku", "label": "SKU", "group": "products", "default": True},
    {
        "key": "product_barcode",
        "label": "Product Barcode",
        "group": "products",
        "default": False,
    },
    {"key": "quantity", "label": "Quantity", "group": "products", "default": True},
    {"key": "unit_price", "label": "Unit Price", "group": "products", "default": True},
    {
        "key": "line_discount",
        "label": "Line Discount",
        "group": "products",
        "default": True,
    },
    {"key": "line_total", "label": "Line Total", "group": "products", "default": True},
    {"key": "warranty", "label": "Warranty", "group": "products", "default": False},
    {
        "key": "customer_name",
        "label": "Customer Name",
        "group": "customer",
        "default": True,
    },
    {
        "key": "customer_phone",
        "label": "Customer Phone",
        "group": "customer",
        "default": False,
    },
    {
        "key": "customer_email",
        "label": "Customer Email",
        "group": "customer",
        "default": False,
    },
    {
        "key": "cashier_name",
        "label": "Cashier Name",
        "group": "staff",
        "default": True,
    },
    {"key": "cashier_id", "label": "Cashier ID", "group": "staff", "default": False},
    {
        "key": "ref_number",
        "label": "Invoice Number",
        "group": "transaction",
        "default": True,
    },
    {
        "key": "transaction_date",
        "label": "Transaction Date",
        "group": "transaction",
        "default": True,
    },
    {
        "key": "transaction_time",
        "label": "Transaction Time",
        "group": "transaction",
        "default": True,
    },
    {"key": "notes", "label": "Notes", "group": "transaction", "default": False},
    {
        "key": "branch_name",
        "label": "Branch Name",
        "group": "branch",
        "default": True,
    },
    {
        "key": "branch_code",
        "label": "Branch Code",
        "group": "branch",
        "default": False,
    },
    {
        "key": "branch_address",
        "label": "Branch Address",
        "group": "branch",
        "default": True,
    },
    {
        "key": "branch_location",
        "label": "Branch Location",
        "group": "branch",
        "default": False,
    },
    {
        "key": "branch_phone",
        "label": "Branch Phone",
        "group": "branch",
        "default": False,
    },
    {
        "key": "warehouse_name",
        "label": "Warehouse Name",
        "group": "warehouse",
        "default": False,
    },
    {
        "key": "warehouse_code",
        "label": "Warehouse Code",
        "group": "warehouse",
        "default": False,
    },
    {
        "key": "warehouse_address",
        "label": "Warehouse Address",
        "group": "warehouse",
        "default": False,
    },
    {"key": "subtotal", "label": "Subtotal", "group": "tax", "default": True},
    {"key": "tax_rate", "label": "Tax Rate", "group": "tax", "default": True},
    {"key": "tax_amount", "label": "Tax Amount", "group": "tax", "default": True},
    {
        "key": "discount_total",
        "label": "Discount Total",
        "group": "tax",
        "default": True,
    },
    {"key": "grand_total", "label": "Grand Total", "group": "tax", "default": True},
    {
        "key": "payment_methods",
        "label": "Payment Methods",
        "group": "payments",
        "default": True,
    },
    {
        "key": "payment_references",
        "label": "Payment References",
        "group": "payments",
        "default": False,
    },
    {
        "key": "loyalty_discount",
        "label": "Loyalty Discount",
        "group": "promotions",
        "default": True,
    },
    {
        "key": "coupon_discount",
        "label": "Coupon Discount",
        "group": "promotions",
        "default": True,
    },
    {
        "key": "voucher_discount",
        "label": "Voucher Discount",
        "group": "promotions",
        "default": True,
    },
    {
        "key": "promotion_discount",
        "label": "Promotion Discount",
        "group": "promotions",
        "default": True,
    },
    {
        "key": "loyalty_points_earned",
        "label": "Loyalty Points Earned",
        "group": "loyalty",
        "default": False,
    },
    {
        "key": "loyalty_points_balance",
        "label": "Loyalty Points Balance",
        "group": "loyalty",
        "default": False,
    },
    {
        "key": "return_policy",
        "label": "Return Policy",
        "group": "policy",
        "default": True,
    },
    {
        "key": "warranty_policy",
        "label": "Warranty Policy",
        "group": "policy",
        "default": False,
    },
    {"key": "footer", "label": "Footer", "group": "footer", "default": True},
    {
        "key": "receipt_barcode",
        "label": "Receipt Barcode",
        "group": "barcode",
        "default": True,
    },
    {
        "key": "product_qr_code",
        "label": "Product QR Code",
        "group": "qr",
        "default": False,
    },
    {
        "key": "receipt_qr_code",
        "label": "Receipt QR Code",
        "group": "qr",
        "default": False,
    },
]


class ReceiptService:
    @classmethod
    def default_enabled_fields(cls) -> dict[str, bool]:
        return {item["key"]: item["default"] for item in RECEIPT_FIELD_CATALOG}

    @classmethod
    def default_enabled_outputs(cls) -> dict[str, bool]:
        return dict(DEFAULT_ENABLED_OUTPUTS)

    @classmethod
    def get_or_create_base_config(cls) -> POSCheckoutReceiptConfig:
        base = POSCheckoutReceiptConfig.objects.first()
        if base is None:
            base = POSCheckoutReceiptConfig.objects.create(
                enabled_fields=cls.default_enabled_fields(),
                enabled_outputs=cls.default_enabled_outputs(),
            )
        else:
            updates: list[str] = []
            if not base.enabled_fields:
                base.enabled_fields = cls.default_enabled_fields()
                updates.append("enabled_fields")
            if not base.enabled_outputs:
                base.enabled_outputs = cls.default_enabled_outputs()
                updates.append("enabled_outputs")
            if updates:
                updates.append("updated_at")
                base.save(update_fields=updates)
        return base

    @classmethod
    def merge_dict_fields(
        cls,
        base_value: dict[str, bool],
        override_value: dict[str, bool] | None,
    ) -> dict[str, bool]:
        merged = dict(base_value)
        if override_value:
            merged.update(override_value)
        return merged

    @classmethod
    def _serialize_devices(cls, branch_id: str | None) -> list[dict[str, Any]]:
        if not branch_id:
            return []
        devices = POSReceiptPrinterDevice.objects.filter(
            branch_id=branch_id, is_active=True
        ).order_by("name")
        return [
            {
                "id": str(device.id),
                "name": device.name,
                "device_key": device.device_key,
                "output_channel": device.output_channel,
                "formatter": device.formatter,
                "paper_profile": device.paper_profile,
                "settings": device.settings or {},
                "connection_config": device.connection_config or {},
                "is_default": device.is_default,
            }
            for device in devices
        ]

    @classmethod
    def effective_config_dict(
        cls,
        base: POSCheckoutReceiptConfig,
        override: POSCheckoutReceiptBranchConfig | None,
        *,
        branch_id: str | None = None,
    ) -> dict[str, Any]:
        base_fields = base.enabled_fields or cls.default_enabled_fields()
        override_fields = override.enabled_fields if override else None
        base_outputs = base.enabled_outputs or cls.default_enabled_outputs()
        override_outputs = override.enabled_outputs if override else None
        data = {
            "available_fields": RECEIPT_FIELD_CATALOG,
            "available_outputs": RECEIPT_OUTPUT_CATALOG,
            "enabled_fields": cls.merge_dict_fields(base_fields, override_fields),
            "enabled_outputs": cls.merge_dict_fields(base_outputs, override_outputs),
            "return_policy_text": base.return_policy_text,
            "header_text": base.header_text,
            "footer_text": base.footer_text,
            "default_output_channel": base.default_output_channel,
            "default_formatter": base.default_formatter,
            "paper_profile": base.paper_profile,
            "printer_settings": base.printer_settings or {},
            "printer_devices": cls._serialize_devices(branch_id),
            "branch_id": branch_id,
        }
        if override is None:
            return data
        if override.return_policy_text is not None:
            data["return_policy_text"] = override.return_policy_text
        if override.header_text is not None:
            data["header_text"] = override.header_text
        if override.footer_text is not None:
            data["footer_text"] = override.footer_text
        if override.default_output_channel:
            data["default_output_channel"] = override.default_output_channel
        if override.default_formatter:
            data["default_formatter"] = override.default_formatter
        if override.paper_profile:
            data["paper_profile"] = override.paper_profile
        if override.printer_settings is not None:
            data["printer_settings"] = override.printer_settings
        return data

    @classmethod
    def get_effective_config(cls, branch: Branch | None = None) -> dict[str, Any]:
        base = cls.get_or_create_base_config()
        override = None
        branch_id = None
        if branch is not None:
            branch_id = str(branch.id)
            override = POSCheckoutReceiptBranchConfig.objects.filter(
                branch=branch
            ).first()
        return cls.effective_config_dict(base, override, branch_id=branch_id)

    @classmethod
    def build_receipt_data(
        cls, sale: Sale, *, config: dict[str, Any] | None = None
    ) -> ReceiptData:
        if config is None:
            config = cls.get_effective_config(sale.branch)
        return ReceiptBuilder.build(sale, config=config)

    @classmethod
    def build_payload(cls, sale: Sale, *, config: dict[str, Any] | None = None) -> dict:
        return cls.build_receipt_data(sale, config=config).to_dict()

    @classmethod
    def build_checkout_receipt_bundle(
        cls,
        sale: Sale,
        *,
        config: dict[str, Any] | None = None,
        render_preview: bool = False,
    ) -> dict[str, Any]:
        if config is None:
            config = cls.get_effective_config(sale.branch)
        receipt = cls.build_receipt_data(sale, config=config)
        receipt_render = None
        if render_preview:
            receipt_render = PrinterService.render_preview(
                receipt,
                default_output_channel=config.get(
                    "default_output_channel", OUTPUT_DIGITAL
                ),
                default_formatter=config.get("default_formatter", FORMATTER_JSON),
                paper_profile=config.get("paper_profile", "thermal_80mm"),
                printer_settings=config.get("printer_settings"),
                enabled_outputs=config.get("enabled_outputs"),
            )
        return {
            "receipt": receipt.to_dict(),
            "receipt_render": receipt_render,
        }
