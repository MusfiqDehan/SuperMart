from decimal import Decimal

from django.db import models

from shared.models import BaseModel


class Cart(BaseModel):
    KIND_GUEST = "guest"
    KIND_CUSTOMER = "customer"
    KIND_CHOICES = [(KIND_GUEST, "Guest"), (KIND_CUSTOMER, "Customer")]

    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default=KIND_GUEST)
    account = models.ForeignKey(
        "ecommerce.CustomerAccount",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="carts",
    )
    guest_secret_hash = models.CharField(max_length=64, blank=True, default="")
    currency = models.CharField(max_length=10, default="USD")

    class Meta:
        ordering = ["-updated_at"]


class CartItem(BaseModel):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        "inventory.Product", on_delete=models.PROTECT, related_name="storefront_cart_items"
    )
    variant = models.ForeignKey(
        "inventory.ProductVariant",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="storefront_cart_items",
    )
    product_package = models.ForeignKey(
        "inventory.ProductPackage",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="storefront_cart_items",
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal("1"))

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["cart", "product", "variant", "product_package"],
                name="uniq_storefront_cart_line",
            )
        ]


class Wishlist(BaseModel):
    account = models.OneToOneField(
        "ecommerce.CustomerAccount",
        on_delete=models.CASCADE,
        related_name="wishlist",
    )


class WishlistItem(BaseModel):
    wishlist = models.ForeignKey(
        Wishlist, on_delete=models.CASCADE, related_name="items"
    )
    product = models.ForeignKey(
        "inventory.Product",
        on_delete=models.CASCADE,
        related_name="storefront_wishlist_items",
    )
    variant = models.ForeignKey(
        "inventory.ProductVariant",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="storefront_wishlist_items",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["wishlist", "product", "variant"],
                name="uniq_storefront_wishlist_line",
            )
        ]
