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
