from django.db import models

from shared.models import BaseModel

from .catalog import Product, ProductVariant


class ProductPackage(BaseModel):
    TYPE_CASE = "case"
    TYPE_CARTON = "carton"
    TYPE_BUNDLE = "bundle"
    PACKAGE_TYPE_CHOICES = [
        (TYPE_CASE, "Case"),
        (TYPE_CARTON, "Carton"),
        (TYPE_BUNDLE, "Bundle"),
    ]

    SELLING_RETAIL = "retail"
    SELLING_WHOLESALE = "wholesale"
    SELLING_TYPE_CHOICES = [
        (SELLING_RETAIL, "Retail"),
        (SELLING_WHOLESALE, "Wholesale"),
    ]

    name = models.CharField(max_length=255)
    sku = models.CharField(max_length=100, unique=True)
    barcode = models.CharField(max_length=100, blank=True, default="")
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="packages",
    )
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="packages",
    )
    unit_quantity = models.PositiveIntegerField(default=1)
    package_type = models.CharField(
        max_length=20,
        choices=PACKAGE_TYPE_CHOICES,
        default=TYPE_CASE,
    )
    selling_type = models.CharField(
        max_length=20,
        choices=SELLING_TYPE_CHOICES,
        blank=True,
        default="",
    )
    barcode_symbology = models.CharField(
        max_length=20,
        choices=Product.SYMBOLOGY_CHOICES,
        default=Product.SYMB_CODE128,
    )

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["barcode"],
                condition=models.Q(barcode__gt=""),
                name="uniq_product_package_barcode_nonempty",
            ),
        ]

    def __str__(self) -> str:
        return self.name

    @property
    def effective_selling_type(self) -> str:
        if self.selling_type:
            return self.selling_type
        return self.product.selling_type
