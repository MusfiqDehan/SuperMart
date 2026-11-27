"""Barcode assignment, scan resolution, and label image generation."""

from __future__ import annotations

import base64
import io
import secrets
import string
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

import qrcode
from barcode import Code128, EAN13, UPCA
from barcode.writer import ImageWriter
from django.db import transaction
from PIL import Image, ImageDraw

from apps.branch.models import Branch
from apps.inventory.models import (
    LabelPreset,
    Product,
    ProductPackage,
    ProductVariant,
    ScanProfile,
    StockLevel,
)
from apps.inventory.models.location import Warehouse
from shared.responses.error_codes import ErrorCode
from shared.responses.exceptions import DomainAPIException

SYMBOLOGY_WRITERS = {
    "code128": Code128,
    "ean13": EAN13,
    "upca": UPCA,
}


@dataclass
class ScanMatch:
    entity_type: str
    product: Product
    variant: ProductVariant | None
    package: ProductPackage | None
    barcode: str
    symbology: str

    @property
    def unit_quantity(self) -> int:
        if self.package:
            return self.package.unit_quantity
        return 1


class BarcodeAssignmentService:
    @classmethod
    def generate_code(cls, *, prefix: str = "SRT") -> str:
        suffix = "".join(secrets.choice(string.digits) for _ in range(10))
        return f"{prefix}{suffix}"

    @classmethod
    def validate_unique(
        cls, barcode: str, *, exclude: dict[str, UUID | None] | None = None
    ) -> None:
        if not barcode:
            return
        exclude = exclude or {}
        product_qs = Product.objects.filter(barcode=barcode)
        if exclude.get("product"):
            product_qs = product_qs.exclude(pk=exclude["product"])
        if product_qs.exists():
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message=f"Barcode '{barcode}' is already assigned to a product.",
                status_code=400,
            )
        variant_qs = ProductVariant.objects.filter(barcode=barcode)
        if exclude.get("variant"):
            variant_qs = variant_qs.exclude(pk=exclude["variant"])
        if variant_qs.exists():
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message=f"Barcode '{barcode}' is already assigned to a variant.",
                status_code=400,
            )
        package_qs = ProductPackage.objects.filter(barcode=barcode)
        if exclude.get("package"):
            package_qs = package_qs.exclude(pk=exclude["package"])
        if package_qs.exists():
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message=f"Barcode '{barcode}' is already assigned to a package.",
                status_code=400,
            )

    @classmethod
    @transaction.atomic
    def assign_unique(
        cls,
        *,
        entity_type: str,
        entity_id: UUID,
        barcode: str | None = None,
    ) -> str:
        if entity_type == "product":
            entity = Product.objects.select_for_update().get(pk=entity_id)
            exclude = {"product": entity.id}
        elif entity_type == "variant":
            entity = ProductVariant.objects.select_for_update().get(pk=entity_id)
            exclude = {"variant": entity.id}
        elif entity_type == "package":
            entity = ProductPackage.objects.select_for_update().get(pk=entity_id)
            exclude = {"package": entity.id}
        else:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Invalid entity_type.",
                status_code=400,
            )

        code = (barcode or "").strip() or cls.generate_code(
            prefix=entity_type[:3].upper()
        )
        cls.validate_unique(code, exclude=exclude)
        entity.barcode = code
        entity.save(update_fields=["barcode", "updated_at"])
        return code

    @classmethod
    def bulk_assign_products(cls, product_ids: list[UUID]) -> list[dict[str, str]]:
        results = []
        for product_id in product_ids:
            product = Product.objects.filter(pk=product_id).first()
            if product is None or product.barcode:
                continue
            code = cls.assign_unique(entity_type="product", entity_id=product_id)
            results.append(
                {
                    "entity_type": "product",
                    "entity_id": str(product_id),
                    "barcode": code,
                }
            )
        return results


class ScanResolutionService:
    @classmethod
    def resolve(cls, code: str) -> ScanMatch:
        normalized = (code or "").strip()
        if not normalized:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Scan code is required.",
                status_code=400,
            )

        package = (
            ProductPackage.objects.select_related(
                "product", "variant", "product__unit", "product__category"
            )
            .filter(barcode=normalized, is_active=True)
            .first()
        )
        if package:
            return ScanMatch(
                entity_type="package",
                product=package.product,
                variant=package.variant,
                package=package,
                barcode=package.barcode,
                symbology=package.barcode_symbology,
            )

        variant = (
            ProductVariant.objects.select_related(
                "product", "product__unit", "product__category"
            )
            .filter(barcode=normalized, is_active=True)
            .first()
        )
        if variant:
            return ScanMatch(
                entity_type="variant",
                product=variant.product,
                variant=variant,
                package=None,
                barcode=variant.barcode,
                symbology=variant.barcode_symbology,
            )

        product = (
            Product.objects.select_related("unit", "category")
            .filter(barcode=normalized, is_active=True)
            .first()
        )
        if product:
            return ScanMatch(
                entity_type="product",
                product=product,
                variant=None,
                package=None,
                barcode=product.barcode,
                symbology=product.barcode_symbology,
            )

        raise DomainAPIException(
            error_code=ErrorCode.NOT_FOUND,
            user_message="No product, variant, or package matched the scan code.",
            status_code=404,
        )

    @classmethod
    def branch_stock(cls, *, branch_id: UUID, match: ScanMatch) -> Decimal:
        if match.package:
            stock = StockLevel.objects.filter(
                location_type=StockLevel.LOCATION_BRANCH,
                branch_id=branch_id,
                product_package=match.package,
            ).first()
            return stock.quantity if stock else Decimal("0")

        stock = StockLevel.objects.filter(
            location_type=StockLevel.LOCATION_BRANCH,
            branch_id=branch_id,
            product=match.product,
            variant=match.variant,
            product_package__isnull=True,
        ).first()
        return stock.quantity if stock else Decimal("0")

    @classmethod
    def warehouse_stock(cls, *, warehouse_id: UUID, match: ScanMatch) -> Decimal:
        if match.package:
            stock = StockLevel.objects.filter(
                location_type=StockLevel.LOCATION_WAREHOUSE,
                warehouse_id=warehouse_id,
                product_package=match.package,
            ).first()
            return stock.quantity if stock else Decimal("0")

        stock = StockLevel.objects.filter(
            location_type=StockLevel.LOCATION_WAREHOUSE,
            warehouse_id=warehouse_id,
            product=match.product,
            variant=match.variant,
            product_package__isnull=True,
        ).first()
        return stock.quantity if stock else Decimal("0")


class BarcodeImageService:
    NUMERIC_SYMBOLOGIES = frozenset({"ean13", "upca"})

    @classmethod
    def resolve_symbology(cls, *, code: str, symbology: str = "code128") -> str:
        preferred = (symbology or "code128").lower()
        if preferred not in SYMBOLOGY_WRITERS:
            return "code128"
        if preferred not in cls.NUMERIC_SYMBOLOGIES:
            return preferred
        if not code.isdigit():
            return "code128"
        if preferred == "ean13" and len(code) not in (12, 13):
            return "code128"
        if preferred == "upca" and len(code) not in (11, 12):
            return "code128"
        return preferred

    @classmethod
    def render_png(cls, *, code: str, symbology: str = "code128") -> bytes:
        effective_symbology = cls.resolve_symbology(code=code, symbology=symbology)
        writer_cls = SYMBOLOGY_WRITERS[effective_symbology]
        buffer = io.BytesIO()
        barcode_obj = writer_cls(code, writer=ImageWriter())
        barcode_obj.write(buffer)
        buffer.seek(0)
        return buffer.read()


class QRCodeImageService:
    @classmethod
    def build_payload(
        cls,
        *,
        code: str,
        profile: ScanProfile | None,
        tenant_host: str = "",
    ) -> str:
        use_url_mode = (
            profile is None or profile.qr_payload_mode == ScanProfile.QR_MODE_URL
        )
        if use_url_mode:
            base = ""
            if profile:
                base = (profile.public_base_url or "").strip()
            if not base and tenant_host:
                base = f"https://{tenant_host}"
            base = base.rstrip("/")
            if base:
                return f"{base}/scan/{code}"
        return code

    @classmethod
    def render_png(cls, *, payload: str, box_size: int = 8) -> bytes:
        qr = qrcode.QRCode(box_size=box_size, border=2)
        qr.add_data(payload)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        buffer.seek(0)
        return buffer.read()


class LabelBatchService:
    DEFAULT_PRINT_FIELDS = {
        "store_name": True,
        "warehouse_name": False,
        "product_name": True,
        "price": True,
        "sku": True,
        "barcode": True,
        "ref_number": False,
        "unit_quantity": False,
        "package_name": False,
    }

    @classmethod
    def _print_fields_for(
        cls,
        profile: ScanProfile | None,
        override: dict[str, bool] | None = None,
    ) -> dict[str, bool]:
        if profile and profile.print_fields:
            merged = dict(cls.DEFAULT_PRINT_FIELDS)
            merged.update(profile.print_fields)
        else:
            merged = dict(cls.DEFAULT_PRINT_FIELDS)
        if override:
            merged.update(override)
        return merged

    @classmethod
    def _scan_fields_for(cls, profile: ScanProfile | None) -> dict[str, bool]:
        defaults = {
            "product_name": True,
            "sku": True,
            "barcode": True,
            "price": True,
            "unit_quantity": True,
            "package_name": True,
            "manufactured_at": True,
            "expires_at": True,
        }
        if profile and profile.scan_fields:
            return dict(profile.scan_fields)
        return defaults

    @classmethod
    def _append_product_date_fields(
        cls,
        payload: dict[str, Any],
        *,
        product: Product,
        flags: dict[str, bool],
    ) -> None:
        if flags.get("manufactured_at") and product.manufactured_at:
            payload["manufactured_at"] = product.manufactured_at.isoformat()
        if flags.get("expires_at") and product.expires_at:
            payload["expires_at"] = product.expires_at.isoformat()

    @classmethod
    def _entity_context(
        cls,
        *,
        entity_type: str,
        entity_id: UUID,
        branch: Branch | None,
    ) -> tuple[ScanMatch, str]:
        if entity_type == "package":
            package = ProductPackage.objects.select_related("product", "variant").get(
                pk=entity_id
            )
            if not package.barcode:
                BarcodeAssignmentService.assign_unique(
                    entity_type="package", entity_id=package.id
                )
                package.refresh_from_db()
            match = ScanMatch(
                entity_type="package",
                product=package.product,
                variant=package.variant,
                package=package,
                barcode=package.barcode,
                symbology=package.barcode_symbology,
            )
            display_name = package.name
        elif entity_type == "variant":
            variant = ProductVariant.objects.select_related("product").get(pk=entity_id)
            if not variant.barcode:
                BarcodeAssignmentService.assign_unique(
                    entity_type="variant", entity_id=variant.id
                )
                variant.refresh_from_db()
            match = ScanMatch(
                entity_type="variant",
                product=variant.product,
                variant=variant,
                package=None,
                barcode=variant.barcode,
                symbology=variant.barcode_symbology,
            )
            display_name = variant.product.name
        elif entity_type == "product":
            product = Product.objects.get(pk=entity_id)
            if not product.barcode:
                BarcodeAssignmentService.assign_unique(
                    entity_type="product", entity_id=product.id
                )
                product.refresh_from_db()
            match = ScanMatch(
                entity_type="product",
                product=product,
                variant=None,
                package=None,
                barcode=product.barcode,
                symbology=product.barcode_symbology,
            )
            display_name = product.name
        else:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Invalid entity_type in batch item.",
                status_code=400,
            )
        return match, display_name

    @classmethod
    def _compose_label_image(
        cls,
        *,
        code_image: bytes,
        print_data: dict[str, str],
        preset: LabelPreset,
    ) -> bytes:
        width_px = max(int(float(preset.width_mm) * 3.78), 120)
        height_px = max(int(float(preset.height_mm) * 3.78), 80)
        canvas = Image.new("RGB", (width_px, height_px), "white")
        draw = ImageDraw.Draw(canvas)
        y = 4
        for key in (
            "store_name",
            "warehouse_name",
            "package_name",
            "product_name",
            "sku",
            "price",
            "barcode",
            "ref_number",
            "unit_quantity",
        ):
            value = print_data.get(key)
            if value:
                draw.text((4, y), value, fill="black")
                y += 14
        code_img = Image.open(io.BytesIO(code_image))
        code_img.thumbnail((width_px - 8, max(height_px - y - 4, 40)))
        canvas.paste(code_img, (4, y))
        out = io.BytesIO()
        canvas.save(out, format="PNG")
        out.seek(0)
        return out.read()

    @classmethod
    def generate_batch(
        cls,
        *,
        items: list[dict[str, Any]],
        preset: LabelPreset,
        profile: ScanProfile | None,
        branch: Branch | None = None,
        warehouse: Warehouse | None = None,
        tenant_host: str = "",
        print_fields_override: dict[str, bool] | None = None,
    ) -> list[dict[str, Any]]:
        print_flags = cls._print_fields_for(profile, print_fields_override)
        scan_flags = cls._scan_fields_for(profile)
        labels: list[dict[str, Any]] = []

        for item in items:
            entity_type = item["entity_type"]
            entity_id = UUID(str(item["entity_id"]))
            quantity = int(item.get("quantity", 1))
            match, display_name = cls._entity_context(
                entity_type=entity_type,
                entity_id=entity_id,
                branch=branch,
            )
            product = match.product
            price = product.price
            if match.variant:
                price = match.variant.price

            print_data: dict[str, str] = {}
            if print_flags.get("store_name") and branch:
                print_data["store_name"] = branch.name
            if print_flags.get("warehouse_name") and warehouse:
                print_data["warehouse_name"] = warehouse.name
            if print_flags.get("package_name") and match.package:
                print_data["package_name"] = match.package.name
            if print_flags.get("product_name"):
                print_data["product_name"] = display_name
            if print_flags.get("sku"):
                print_data["sku"] = (
                    match.package.sku
                    if match.package
                    else (match.variant.sku if match.variant else product.sku)
                )
            if print_flags.get("price"):
                print_data["price"] = f"Price: {price}"
            if print_flags.get("barcode"):
                print_data["barcode"] = match.barcode
            if print_flags.get("ref_number"):
                print_data["ref_number"] = f"Ref: {match.barcode}"
            if print_flags.get("unit_quantity") and match.package:
                print_data["unit_quantity"] = f"Units: {match.package.unit_quantity}"

            scan_payload: dict[str, Any] = {}
            if scan_flags.get("product_name"):
                scan_payload["product_name"] = display_name
            if scan_flags.get("sku"):
                scan_payload["sku"] = print_data.get("sku", "")
            if scan_flags.get("barcode"):
                scan_payload["barcode"] = match.barcode
            if scan_flags.get("price"):
                scan_payload["price"] = str(price)
            if scan_flags.get("unit_quantity") and match.package:
                scan_payload["unit_quantity"] = match.package.unit_quantity
            if scan_flags.get("package_name") and match.package:
                scan_payload["package_name"] = match.package.name
            cls._append_product_date_fields(
                scan_payload,
                product=product,
                flags=scan_flags,
            )

            encoded_value = QRCodeImageService.build_payload(
                code=match.barcode,
                profile=profile,
                tenant_host=tenant_host,
            )

            if preset.code_type == LabelPreset.CODE_QRCODE:
                raw_code = QRCodeImageService.render_png(payload=encoded_value)
            else:
                symbology = preset.symbology or match.symbology
                raw_code = BarcodeImageService.render_png(
                    code=match.barcode, symbology=symbology
                )

            composed = cls._compose_label_image(
                code_image=raw_code,
                print_data=print_data,
                preset=preset,
            )
            image_b64 = base64.b64encode(composed).decode("ascii")

            for _ in range(max(quantity, 1)):
                labels.append(
                    {
                        "entity_type": match.entity_type,
                        "entity_id": str(entity_id),
                        "encoded_value": encoded_value,
                        "image_base64": image_b64,
                        "print_fields": print_data,
                        "scan_payload": scan_payload,
                    }
                )
        return labels
