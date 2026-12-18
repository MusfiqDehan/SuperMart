from decimal import Decimal

from django.db import connection
from django.db.models import Prefetch, Sum

from apps.ecommerce.models import ProductReview
from apps.ecommerce.services.access import (
    get_storefront_settings,
    resolved_storefront_layout,
)
from apps.inventory.models import Category, POSConfig, Product, ProductVariant, StockLevel


def _pos_currency() -> str:
    config = POSConfig.objects.first()
    return config.currency if config else "USD"


def published_products():
    return (
        Product.objects.filter(is_active=True, is_published=True)
        .select_related("category", "brand", "unit")
        .prefetch_related(
            Prefetch("variants", queryset=ProductVariant.objects.filter(is_active=True))
        )
    )


def bulk_branch_stock_map(products) -> dict:
    """Bulk-aggregate branch StockLevel quantities for a collection of products."""
    product_ids = [p.id for p in products]
    if not product_ids:
        return {}
    rows = (
        StockLevel.objects.filter(
            product_id__in=product_ids,
            location_type=StockLevel.LOCATION_BRANCH,
        )
        .values("product_id")
        .annotate(total=Sum("quantity"))
    )
    return {row["product_id"]: row["total"] or Decimal("0") for row in rows}


def serialize_product(
    product: Product,
    *,
    include_variants: bool = True,
    stock_qty: Decimal | None = None,
) -> dict:
    if stock_qty is not None:
        qty = stock_qty
    else:
        qty = (
            StockLevel.objects.filter(
                product=product, location_type=StockLevel.LOCATION_BRANCH
            )
            .aggregate(total=Sum("quantity"))
            .get("total")
            or Decimal("0")
        )
    payload = {
        "id": str(product.id),
        "name": product.name,
        "slug": product.slug,
        "sku": product.sku,
        "description": product.description,
        "price": str(product.price),
        "images": product.images or [],
        "category": (
            {"id": str(product.category_id), "name": product.category.name}
            if product.category_id
            else None
        ),
        "featured": bool(product.storefront_featured),
        "in_stock": qty > 0,
        "quantity_available": str(qty),
    }
    if include_variants:
        payload["variants"] = [
            {
                "id": str(variant.id),
                "sku": variant.sku,
                "price": str(variant.price or product.price),
                "attributes": variant.attributes or {},
            }
            for variant in product.variants.all()
        ]
    return payload


def serialize_category(category: Category) -> dict:
    return {
        "id": str(category.id),
        "name": category.name,
        "slug": category.slug,
        "parent_id": str(category.parent_id) if category.parent_id else None,
    }


def catalog_home_payload() -> dict:
    settings_row = get_storefront_settings()
    tenant = getattr(connection, "tenant", None)
    visibility, order = resolved_storefront_layout(tenant, settings_row)
    products = list(published_products()[:24])
    featured_ids = [str(x) for x in (settings_row.featured_product_ids or []) if x]
    if featured_ids:
        featured = list(published_products().filter(id__in=featured_ids)[:8])
    else:
        featured = [p for p in products if p.storefront_featured][:8] or products[:8]
    category_ids = [str(x) for x in (settings_row.featured_category_ids or []) if x]
    categories_qs = Category.objects.filter(is_active=True).order_by("name")
    if category_ids:
        categories = list(categories_qs.filter(id__in=category_ids)[:16]) or list(
            categories_qs[:16]
        )
    else:
        categories = list(categories_qs[:16])
    reviews = list(
        ProductReview.objects.filter(status=ProductReview.STATUS_APPROVED)
        .select_related("product")
        .order_by("-created_at")[:6]
    )
    stock_map = bulk_branch_stock_map(list(featured) + list(products[:12]))
    return {
        "currency": _pos_currency(),
        "announcement": settings_row.announcement,
        "commerce_cta": {
            "label": settings_row.commerce_cta_label,
            "url": settings_row.commerce_cta_url,
        },
        "section_visibility": visibility,
        "section_order": order,
        "categories": [serialize_category(c) for c in categories],
        "featured_products": [
            serialize_product(
                p, include_variants=False, stock_qty=stock_map.get(p.id, Decimal("0"))
            )
            for p in featured
        ],
        "new_products": [
            serialize_product(
                p, include_variants=False, stock_qty=stock_map.get(p.id, Decimal("0"))
            )
            for p in products[:12]
        ],
        "reviews": [
            {
                "id": str(review.id),
                "rating": review.rating,
                "title": review.title,
                "body": review.body,
                "product_name": review.product.name,
                "verified": review.is_verified_purchase,
            }
            for review in reviews
        ],
    }
