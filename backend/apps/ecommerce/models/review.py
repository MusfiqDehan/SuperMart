from django.db import models

from shared.models import BaseModel


class ProductReview(BaseModel):
    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
    ]

    product = models.ForeignKey(
        "inventory.Product",
        on_delete=models.CASCADE,
        related_name="storefront_reviews",
    )
    account = models.ForeignKey(
        "ecommerce.CustomerAccount",
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    order = models.ForeignKey(
        "ecommerce.EcommerceOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviews",
    )
    rating = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=160, blank=True, default="")
    body = models.TextField(blank=True, default="")
    is_verified_purchase = models.BooleanField(default=False)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING
    )
    moderated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["product", "account"],
                name="uniq_storefront_review_per_product",
            )
        ]
        indexes = [
            models.Index(fields=["product", "status"], name="idx_ecom_review_prod_st"),
        ]
