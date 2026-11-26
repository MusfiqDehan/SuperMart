from __future__ import annotations

from django.conf import settings
from django.db import models

from apps.branch.models import Branch
from shared.models import BaseModel

from .catalog import Product, ProductVariant
from .location import Warehouse
from .packaging import ProductPackage


class StockLevel(BaseModel):
    LOCATION_BRANCH = "branch"
    LOCATION_WAREHOUSE = "warehouse"
    LOCATION_TYPE_CHOICES = [
        (LOCATION_BRANCH, "Branch"),
        (LOCATION_WAREHOUSE, "Warehouse"),
    ]

    location_type = models.CharField(max_length=20, choices=LOCATION_TYPE_CHOICES)
    branch = models.ForeignKey(
        Branch,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="stock_levels",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="stock_levels",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="stock_levels",
    )
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="stock_levels",
    )
    product_package = models.ForeignKey(
        ProductPackage,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="stock_levels",
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    qty_alert = models.DecimalField(max_digits=14, decimal_places=3, default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["branch", "product"],
                condition=models.Q(
                    location_type="branch",
                    variant__isnull=True,
                    product_package__isnull=True,
                ),
                name="uniq_branch_stock_product_no_variant",
            ),
            models.UniqueConstraint(
                fields=["branch", "product", "variant"],
                condition=models.Q(
                    location_type="branch",
                    variant__isnull=False,
                ),
                name="uniq_branch_stock_product_with_variant",
            ),
            models.UniqueConstraint(
                fields=["warehouse", "product"],
                condition=models.Q(
                    location_type="warehouse",
                    variant__isnull=True,
                    product_package__isnull=True,
                ),
                name="uniq_warehouse_stock_product_no_variant",
            ),
            models.UniqueConstraint(
                fields=["warehouse", "product", "variant"],
                condition=models.Q(
                    location_type="warehouse",
                    variant__isnull=False,
                ),
                name="uniq_warehouse_stock_product_with_variant",
            ),
            models.UniqueConstraint(
                fields=["branch", "product_package"],
                condition=models.Q(
                    location_type="branch",
                    product_package__isnull=False,
                ),
                name="uniq_branch_stock_product_package",
            ),
        ]
        indexes = [
            models.Index(fields=["location_type", "branch"]),
            models.Index(fields=["location_type", "warehouse"]),
            models.Index(fields=["product"]),
            models.Index(
                fields=["branch", "product"],
                name="inv_stock_branch_product",
            ),
        ]

    def __str__(self) -> str:
        loc = self.branch or self.warehouse
        return f"{self.product.sku} @ {loc} = {self.quantity}"


class StockMovement(BaseModel):
    MOVEMENT_SALE = "sale"
    MOVEMENT_SALE_CANCEL = "sale_cancel"
    MOVEMENT_ADJUSTMENT = "adjustment"
    MOVEMENT_TRANSFER_OUT = "transfer_out"
    MOVEMENT_TRANSFER_IN = "transfer_in"
    MOVEMENT_PURCHASE_RECEIPT = "purchase_receipt"
    MOVEMENT_ECOMMERCE_RESERVE = "ecommerce_reserve"
    MOVEMENT_ECOMMERCE_RELEASE = "ecommerce_release"
    MOVEMENT_TYPE_CHOICES = [
        (MOVEMENT_SALE, "Sale"),
        (MOVEMENT_SALE_CANCEL, "Sale Cancel"),
        (MOVEMENT_ADJUSTMENT, "Adjustment"),
        (MOVEMENT_TRANSFER_OUT, "Transfer Out"),
        (MOVEMENT_TRANSFER_IN, "Transfer In"),
        (MOVEMENT_PURCHASE_RECEIPT, "Purchase Receipt"),
        (MOVEMENT_ECOMMERCE_RESERVE, "Ecommerce Reserve"),
        (MOVEMENT_ECOMMERCE_RELEASE, "Ecommerce Release"),
    ]

    stock_level = models.ForeignKey(
        StockLevel,
        on_delete=models.PROTECT,
        related_name="movements",
    )
    movement_type = models.CharField(max_length=30, choices=MOVEMENT_TYPE_CHOICES)
    quantity_delta = models.DecimalField(max_digits=14, decimal_places=3)
    reference_type = models.CharField(max_length=50, blank=True, default="")
    reference_id = models.UUIDField(null=True, blank=True)
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_movements",
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["stock_level", "created_at"],
                name="inv_move_stock_created",
            ),
            models.Index(
                fields=["reference_type", "reference_id"],
                name="inv_move_reference",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.movement_type} {self.quantity_delta}"


class StockAdjustment(BaseModel):
    branch = models.ForeignKey(
        Branch,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="stock_adjustments",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="stock_adjustments",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="stock_adjustments",
    )
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_adjustments",
    )
    quantity_before = models.DecimalField(max_digits=14, decimal_places=3)
    quantity_after = models.DecimalField(max_digits=14, decimal_places=3)
    reason = models.TextField(blank=True, default="")
    responsible_person = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_adjustments",
    )

    class Meta:
        ordering = ["-created_at"]


class StockTransfer(BaseModel):
    TYPE_BRANCH_BRANCH = "branch_branch"
    TYPE_WAREHOUSE_BRANCH = "warehouse_branch"
    TYPE_WAREHOUSE_WAREHOUSE = "warehouse_warehouse"
    TRANSFER_TYPE_CHOICES = [
        (TYPE_BRANCH_BRANCH, "Branch to Branch"),
        (TYPE_WAREHOUSE_BRANCH, "Warehouse to Branch"),
        (TYPE_WAREHOUSE_WAREHOUSE, "Warehouse to Warehouse"),
    ]

    STATUS_DRAFT = "draft"
    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_IN_TRANSIT = "in_transit"
    STATUS_RECEIVED = "received"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_PENDING, "Pending"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_IN_TRANSIT, "In Transit"),
        (STATUS_RECEIVED, "Received"),
        (STATUS_REJECTED, "Rejected"),
    ]

    transfer_type = models.CharField(max_length=30, choices=TRANSFER_TYPE_CHOICES)
    source_branch = models.ForeignKey(
        Branch,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="outgoing_transfers",
    )
    source_warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="outgoing_transfers",
    )
    target_branch = models.ForeignKey(
        Branch,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="incoming_transfers",
    )
    target_warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="incoming_transfers",
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_DRAFT,
    )
    ref_number = models.CharField(max_length=50, unique=True)
    notes = models.TextField(blank=True, default="")
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="requested_transfers",
    )

    class Meta:
        ordering = ["-created_at"]


class StockTransferLine(BaseModel):
    transfer = models.ForeignKey(
        StockTransfer,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    quantity_requested = models.DecimalField(max_digits=14, decimal_places=3)
    quantity_approved = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    quantity_received = models.DecimalField(max_digits=14, decimal_places=3, default=0)


class StockRequest(BaseModel):
    TYPE_BRANCH_TRANSFER = "branch_transfer"
    TYPE_WAREHOUSE_FULFILLMENT = "warehouse_fulfillment"
    REQUEST_TYPE_CHOICES = [
        (TYPE_BRANCH_TRANSFER, "Branch Transfer"),
        (TYPE_WAREHOUSE_FULFILLMENT, "Warehouse Fulfillment"),
    ]

    STATUS_DRAFT = "draft"
    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_FULFILLED = "fulfilled"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_PENDING, "Pending"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_FULFILLED, "Fulfilled"),
        (STATUS_REJECTED, "Rejected"),
    ]

    PRIORITY_LOW = "low"
    PRIORITY_NORMAL = "normal"
    PRIORITY_HIGH = "high"
    PRIORITY_CHOICES = [
        (PRIORITY_LOW, "Low"),
        (PRIORITY_NORMAL, "Normal"),
        (PRIORITY_HIGH, "High"),
    ]

    request_type = models.CharField(max_length=30, choices=REQUEST_TYPE_CHOICES)
    requesting_branch = models.ForeignKey(
        Branch,
        on_delete=models.PROTECT,
        related_name="stock_requests",
    )
    source_branch = models.ForeignKey(
        Branch,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fulfilling_stock_requests",
    )
    source_warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fulfilling_stock_requests",
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_DRAFT,
    )
    priority = models.CharField(
        max_length=20,
        choices=PRIORITY_CHOICES,
        default=PRIORITY_NORMAL,
    )
    ref_number = models.CharField(max_length=50, unique=True)
    notes = models.TextField(blank=True, default="")
    # Actors for the fulfilment workflow. A branch raises the request; its own
    # manager approves or rejects it; the warehouse manager scoped to
    # `source_warehouse` fulfils it. These were absent, so the request had no
    # way to record who did what.
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_requests",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_stock_requests",
    )
    fulfilled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="fulfilled_stock_requests",
    )
    # The transfer produced by `fulfil`, kept so a fulfilled request is
    # traceable and cannot be fulfilled twice.
    fulfilled_transfer = models.OneToOneField(
        "StockTransfer",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fulfilled_request",
    )

    class Meta:
        ordering = ["-created_at"]


class StockRequestLine(BaseModel):
    request = models.ForeignKey(
        StockRequest,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    quantity_requested = models.DecimalField(max_digits=14, decimal_places=3)
    quantity_approved = models.DecimalField(max_digits=14, decimal_places=3, default=0)
