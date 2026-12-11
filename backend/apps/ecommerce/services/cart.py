from decimal import Decimal

from django.db import transaction

from apps.ecommerce.auth import hash_secret, mint_secret
from apps.ecommerce.models import Cart, CartItem, CustomerAccount
from apps.ecommerce.services.catalog import published_products
from apps.inventory.models import Product
from shared.responses.error_codes import ErrorCode
from shared.responses.exceptions import DomainAPIException


def _parse_cart_cookie(raw: str | None) -> tuple[str, str]:
    if not raw or ":" not in raw:
        return "", ""
    cart_id, secret = raw.split(":", 1)
    return cart_id, secret


def get_or_create_cart(
    *, account: CustomerAccount | None, cart_cookie: str | None
) -> tuple[Cart, str | None]:
    new_cookie = None
    if account is not None:
        cart, _ = Cart.objects.get_or_create(
            account=account, kind=Cart.KIND_CUSTOMER, defaults={"is_published": True}
        )
        return cart, None

    cart_id, secret = _parse_cart_cookie(cart_cookie)
    if cart_id and secret:
        cart = Cart.objects.filter(
            pk=cart_id, kind=Cart.KIND_GUEST, guest_secret_hash=hash_secret(secret)
        ).first()
        if cart is not None:
            return cart, None

    secret = mint_secret()
    cart = Cart.objects.create(
        kind=Cart.KIND_GUEST, guest_secret_hash=hash_secret(secret), is_published=True
    )
    new_cookie = f"{cart.id}:{secret}"
    return cart, new_cookie


def assert_published_product(product: Product) -> None:
    if not published_products().filter(pk=product.pk).exists():
        raise DomainAPIException(
            error_code=ErrorCode.PRODUCT_NOT_FOUND,
            user_message="This product is not available in the storefront.",
            status_code=404,
        )


@transaction.atomic
def add_item(cart: Cart, *, product: Product, quantity: Decimal, variant=None, package=None) -> CartItem:
    assert_published_product(product)
    if quantity <= 0:
        raise DomainAPIException(
            error_code=ErrorCode.VALIDATION_ERROR,
            user_message="Quantity must be greater than zero.",
            status_code=400,
        )
    item, created = CartItem.objects.select_for_update().get_or_create(
        cart=cart,
        product=product,
        variant=variant,
        product_package=package,
        defaults={"quantity": quantity, "is_published": True},
    )
    if not created:
        item.quantity += quantity
        item.save(update_fields=["quantity", "updated_at"])
    return item


@transaction.atomic
def update_item_quantity(
    cart: Cart,
    *,
    product: Product,
    quantity: Decimal,
    variant=None,
    package=None,
) -> CartItem | None:
    item = (
        CartItem.objects.select_for_update()
        .filter(
            cart=cart,
            product=product,
            variant=variant,
            product_package=package,
        )
        .first()
    )
    if quantity <= 0:
        if item is not None:
            item.delete()
        return None
    assert_published_product(product)
    if item is None:
        return CartItem.objects.create(
            cart=cart,
            product=product,
            variant=variant,
            product_package=package,
            quantity=quantity,
            is_published=True,
        )
    item.quantity = quantity
    item.save(update_fields=["quantity", "updated_at"])
    return item


@transaction.atomic
def remove_item(cart: Cart, *, product_id=None, variant_id=None, item_id=None) -> int:
    qs = cart.items.all()
    if item_id:
        qs = qs.filter(pk=item_id)
    elif product_id:
        qs = qs.filter(product_id=product_id)
        if variant_id:
            qs = qs.filter(variant_id=variant_id)
    else:
        return 0
    count, _ = qs.delete()
    return count


@transaction.atomic
def clear_cart(cart: Cart) -> None:
    cart.items.all().delete()


@transaction.atomic
def sync_offline_cart(cart: Cart, *, items_payload: list[dict], branch=None) -> list[dict]:
    """Reconcile offline PWA cart lines against live catalog and branch stock."""
    from apps.inventory.models import ProductVariant, StockLevel

    adjustments: list[dict] = []
    cart.items.all().delete()

    for raw in items_payload:
        product_id = raw.get("product_id")
        variant_id = raw.get("variant_id")
        try:
            wanted = Decimal(str(raw.get("quantity") or 0))
        except Exception:
            continue
        if wanted <= 0:
            continue
        product = published_products().filter(pk=product_id).first()
        if product is None:
            adjustments.append(
                {
                    "product_id": str(product_id),
                    "reason": "unavailable",
                    "requested": str(wanted),
                    "applied": "0",
                }
            )
            continue
        variant = (
            ProductVariant.objects.filter(pk=variant_id, product=product).first()
            if variant_id
            else None
        )
        applied = wanted
        if branch is not None:
            level = StockLevel.objects.filter(
                location_type=StockLevel.LOCATION_BRANCH,
                branch=branch,
                product=product,
                variant=variant,
            ).first()
            available = level.quantity if level else Decimal("0")
            if available <= 0:
                adjustments.append(
                    {
                        "product_id": str(product.id),
                        "product_name": product.name,
                        "reason": "out_of_stock",
                        "requested": str(wanted),
                        "applied": "0",
                    }
                )
                continue
            if wanted > available:
                applied = available
                adjustments.append(
                    {
                        "product_id": str(product.id),
                        "product_name": product.name,
                        "reason": "stock_clamped",
                        "requested": str(wanted),
                        "applied": str(applied),
                    }
                )
        CartItem.objects.create(
            cart=cart,
            product=product,
            variant=variant,
            quantity=applied,
            is_published=True,
        )
    return adjustments


def merge_guest_cart_into_account(guest_cart: Cart, account: CustomerAccount) -> Cart:
    account_cart, _ = Cart.objects.get_or_create(
        account=account, kind=Cart.KIND_CUSTOMER, defaults={"is_published": True}
    )
    for line in guest_cart.items.all():
        add_item(
            account_cart,
            product=line.product,
            quantity=line.quantity,
            variant=line.variant,
            package=line.product_package,
        )
    guest_cart.delete()
    return account_cart
