"""Helpers for building POS catalog rows from scan matches."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from django.db.models import Count, Q
from django.utils import timezone

from apps.inventory.models import Product, ProductVariant, StockLevel
from apps.inventory.services.barcode import ScanMatch, ScanResolutionService
from shared.responses.error_codes import ErrorCode
from shared.responses.exceptions import DomainAPIException


def sellable_product_q() -> Q:
    """Active catalog rows that are not past their expiry date."""
    today = timezone.localdate()
    return Q(is_active=True) & (Q(expires_at__isnull=True) | Q(expires_at__gte=today))


def is_product_sellable(product: Product) -> bool:
    if not product.is_active:
        return False
    if product.expires_at and product.expires_at < timezone.localdate():
        return False
    return True


def assert_product_sellable(product: Product) -> None:
    if not is_product_sellable(product):
        raise DomainAPIException(
            error_code=ErrorCode.VALIDATION_ERROR,
            user_message="This product is expired or inactive and cannot be sold.",
            status_code=400,
        )


def branch_base_stock_by_product(
    *, branch_id: UUID, product_ids: list
) -> dict[UUID, Decimal]:
    """Branch sellable-unit stock (excludes variant and package stock rows)."""
    if not product_ids:
        return {}
    rows = StockLevel.objects.filter(
        location_type=StockLevel.LOCATION_BRANCH,
        branch_id=branch_id,
        product_id__in=product_ids,
        variant__isnull=True,
        product_package__isnull=True,
    ).values_list("product_id", "quantity")
    return {product_id: quantity for product_id, quantity in rows}


def format_decimal(value) -> str:
    if value is None:
        return "0"
    text = str(value)
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def pos_row_from_match(*, match: ScanMatch, branch_id: UUID) -> dict:
    product = match.product
    stock_qty = ScanResolutionService.branch_stock(branch_id=branch_id, match=match)
    images = product.images or []

    if match.package:
        name = match.package.name
        sku = match.package.sku
        price = product.price
        selling_type = match.package.effective_selling_type
    elif match.variant:
        name = f"{product.name} ({match.variant.sku})"
        sku = match.variant.sku
        price = match.variant.price
        selling_type = product.selling_type
    else:
        name = product.name
        sku = product.sku
        price = product.price
        selling_type = product.selling_type

    return {
        "id": str(product.id),
        "name": name,
        "sku": sku,
        "barcode": match.barcode,
        "price": format_decimal(price),
        "available_stock": format_decimal(stock_qty),
        "category_id": str(product.category_id) if product.category_id else None,
        "category_name": product.category.name if product.category_id else "",
        "image": images[0] if images else "",
        "tax_type": product.tax_type,
        "unit_name": product.unit.name if product.unit_id else "",
        "selling_type": selling_type,
        "entity_type": match.entity_type,
        "variant_id": str(match.variant.id) if match.variant else None,
        "package_id": str(match.package.id) if match.package else None,
        "unit_quantity": match.unit_quantity,
    }


def pos_row_from_product(
    *, product: Product, branch_id: UUID, variant: ProductVariant | None = None
) -> dict:
    from apps.inventory.models import StockLevel

    stock = StockLevel.objects.filter(
        location_type=StockLevel.LOCATION_BRANCH,
        branch_id=branch_id,
        product=product,
        variant=variant,
        product_package__isnull=True,
    ).first()
    stock_qty = stock.quantity if stock else Decimal("0")
    images = product.images or []
    if variant:
        name = f"{product.name} ({variant.sku})"
        sku = variant.sku
        price = variant.price
        barcode = variant.barcode or ""
    else:
        name = product.name
        sku = product.sku
        price = product.price
        barcode = product.barcode or ""

    return {
        "id": str(product.id),
        "name": name,
        "sku": sku,
        "barcode": barcode,
        "price": format_decimal(price),
        "available_stock": format_decimal(stock_qty),
        "category_id": str(product.category_id) if product.category_id else None,
        "category_name": product.category.name if product.category_id else "",
        "image": images[0] if images else "",
        "tax_type": product.tax_type,
        "unit_name": product.unit.name if product.unit_id else "",
        "selling_type": product.selling_type,
        "entity_type": "variant" if variant else "product",
        "variant_id": str(variant.id) if variant else None,
        "package_id": None,
        "unit_quantity": 1,
    }


def pos_product_queryset(
    *,
    search: str = "",
    category: str = "",
    selling_type: str = "",
    in_stock_only: bool = False,
    branch_id: UUID | None = None,
):
    products = Product.objects.filter(sellable_product_q())
    if search:
        products = products.filter(
            Q(name__icontains=search)
            | Q(sku__icontains=search)
            | Q(barcode__icontains=search)
        )
    if category:
        products = products.filter(category_id=category)
    if selling_type:
        products = products.filter(selling_type=selling_type)
    if in_stock_only and branch_id:
        stocked_ids = StockLevel.objects.filter(
            location_type=StockLevel.LOCATION_BRANCH,
            branch_id=branch_id,
            variant__isnull=True,
            product_package__isnull=True,
            quantity__gt=0,
        ).values_list("product_id", flat=True)
        products = products.filter(id__in=stocked_ids)
    return products


def pos_category_product_counts(
    *,
    branch_id: UUID | None = None,
    selling_type: str = "",
    in_stock_only: bool = False,
) -> dict[str, int | dict[str, int]]:
    products = pos_product_queryset(
        selling_type=selling_type,
        in_stock_only=in_stock_only,
        branch_id=branch_id,
    )
    total = products.count()
    by_category = {
        str(row["category_id"]): row["count"]
        for row in products.exclude(category_id__isnull=True)
        .values("category_id")
        .annotate(count=Count("id"))
    }
    return {"total": total, "by_category": by_category}
