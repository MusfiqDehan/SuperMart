from django.contrib.postgres.indexes import GinIndex
from django.db import models

from shared.models import BaseModel


class Category(BaseModel):
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Brand(BaseModel):
    name = models.CharField(max_length=255)
    logo = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Unit(BaseModel):
    name = models.CharField(max_length=100)
    short_name = models.CharField(max_length=20)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Warranty(BaseModel):
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    duration_days = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class VariantAttribute(BaseModel):
    name = models.CharField(max_length=255)
    values = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Product(BaseModel):
    TYPE_SINGLE = "single"
    TYPE_VARIABLE = "variable"
    PRODUCT_TYPE_CHOICES = [
        (TYPE_SINGLE, "Single"),
        (TYPE_VARIABLE, "Variable"),
    ]

    SELLING_RETAIL = "retail"
    SELLING_WHOLESALE = "wholesale"
    SELLING_TYPE_CHOICES = [
        (SELLING_RETAIL, "Retail"),
        (SELLING_WHOLESALE, "Wholesale"),
    ]

    TAX_INCLUSIVE = "inclusive"
    TAX_EXCLUSIVE = "exclusive"
    TAX_NONE = "none"
    TAX_TYPE_CHOICES = [
        (TAX_INCLUSIVE, "Inclusive"),
        (TAX_EXCLUSIVE, "Exclusive"),
        (TAX_NONE, "None"),
    ]

    DISCOUNT_PERCENTAGE = "percentage"
    DISCOUNT_CASH = "cash"
    DISCOUNT_TYPE_CHOICES = [
        (DISCOUNT_PERCENTAGE, "Percentage"),
        (DISCOUNT_CASH, "Cash"),
    ]

    SYMB_CODE128 = "code128"
    SYMB_EAN13 = "ean13"
    SYMB_UPCA = "upca"
    SYMBOLOGY_CHOICES = [
        (SYMB_CODE128, "Code 128"),
        (SYMB_EAN13, "EAN-13"),
        (SYMB_UPCA, "UPC-A"),
    ]

    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    sku = models.CharField(max_length=100, unique=True)
    barcode = models.CharField(max_length=100, blank=True, default="")
    barcode_symbology = models.CharField(
        max_length=20,
        choices=SYMBOLOGY_CHOICES,
        default=SYMB_CODE128,
    )
    description = models.TextField(blank=True, default="")
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
    )
    brand = models.ForeignKey(
        Brand,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
    )
    unit = models.ForeignKey(
        Unit,
        on_delete=models.PROTECT,
        related_name="products",
    )
    warranty = models.ForeignKey(
        Warranty,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
    )
    branch = models.ForeignKey(
        "branch.Branch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
    )
    warehouse = models.ForeignKey(
        "inventory.Warehouse",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
    )
    manufacturer = models.CharField(max_length=255, blank=True, default="")
    discount_type = models.CharField(
        max_length=20,
        choices=DISCOUNT_TYPE_CHOICES,
        blank=True,
        default="",
    )
    discount_value = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
    )
    product_type = models.CharField(
        max_length=20,
        choices=PRODUCT_TYPE_CHOICES,
        default=TYPE_SINGLE,
    )
    selling_type = models.CharField(
        max_length=20,
        choices=SELLING_TYPE_CHOICES,
        default=SELLING_RETAIL,
    )
    tax_type = models.CharField(
        max_length=20,
        choices=TAX_TYPE_CHOICES,
        default=TAX_EXCLUSIVE,
    )
    price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    min_qty_alert = models.PositiveIntegerField(default=0)
    manufactured_at = models.DateField(null=True, blank=True)
    expires_at = models.DateField(null=True, blank=True)
    images = models.JSONField(default=list, blank=True)
    storefront_featured = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["barcode"],
                condition=models.Q(barcode__gt=""),
                name="uniq_product_barcode_nonempty",
            ),
        ]
        indexes = [
            GinIndex(
                fields=["name"],
                name="inv_product_name_trgm",
                opclasses=["gin_trgm_ops"],
            ),
            GinIndex(
                fields=["sku"],
                name="inv_product_sku_trgm",
                opclasses=["gin_trgm_ops"],
            ),
            GinIndex(
                fields=["barcode"],
                name="inv_product_barcode_trgm",
                opclasses=["gin_trgm_ops"],
            ),
            models.Index(
                fields=["is_active", "is_published"],
                name="inv_prod_active_pub_idx",
            ),
            models.Index(
                fields=["is_active", "expires_at"],
                name="inv_prod_active_exp_idx",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class ProductVariant(BaseModel):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="variants",
    )
    sku = models.CharField(max_length=100, unique=True)
    barcode = models.CharField(max_length=100, blank=True, default="")
    barcode_symbology = models.CharField(
        max_length=20,
        choices=Product.SYMBOLOGY_CHOICES,
        default=Product.SYMB_CODE128,
    )
    attributes = models.JSONField(default=dict, blank=True)
    price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        ordering = ["sku"]
        constraints = [
            models.UniqueConstraint(
                fields=["barcode"],
                condition=models.Q(barcode__gt=""),
                name="uniq_product_variant_barcode_nonempty",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.product.name} ({self.sku})"
