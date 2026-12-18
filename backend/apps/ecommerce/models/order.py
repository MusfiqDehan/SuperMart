from decimal import Decimal

from django.db import models

from shared.models import BaseModel


class EcommerceOrder(BaseModel):
    STATUS_PENDING_PAYMENT = "pending_payment"
    STATUS_PENDING_VERIFICATION = "pending_verification"
    STATUS_CONFIRMED = "confirmed"
    STATUS_FULFILLING = "fulfilling"
    STATUS_FULFILLED = "fulfilled"
    STATUS_CANCELLED = "cancelled"
    STATUS_EXPIRED = "expired"
    STATUS_PAID_UNFULFILLABLE = "paid_unfulfillable"
    STATUS_CHOICES = [
        (STATUS_PENDING_PAYMENT, "Pending payment"),
        (STATUS_PENDING_VERIFICATION, "Pending payment verification"),
        (STATUS_CONFIRMED, "Confirmed"),
        (STATUS_FULFILLING, "Fulfilling"),
        (STATUS_FULFILLED, "Fulfilled"),
        (STATUS_CANCELLED, "Cancelled"),
        (STATUS_EXPIRED, "Expired"),
        (STATUS_PAID_UNFULFILLABLE, "Paid unfulfillable"),
    ]

    PAYMENT_COD = "cod"
    PAYMENT_SSLCOMMERZ = "sslcommerz"
    PAYMENT_STRIPE = "stripe"
    PAYMENT_BKASH_PERSONAL = "bkash_personal"
    PAYMENT_BKASH_MERCHANT = "bkash_merchant"
    PAYMENT_CHOICES = [
        (PAYMENT_COD, "Cash on delivery"),
        (PAYMENT_SSLCOMMERZ, "SSLCommerz"),
        (PAYMENT_STRIPE, "Stripe"),
        (PAYMENT_BKASH_PERSONAL, "bKash Personal"),
        (PAYMENT_BKASH_MERCHANT, "bKash Merchant"),
    ]

    order_number = models.CharField(max_length=40, unique=True, db_index=True)
    idempotency_key = models.CharField(max_length=80, unique=True, db_index=True)
    guest_access_hash = models.CharField(max_length=64, blank=True, default="")
    account = models.ForeignKey(
        "ecommerce.CustomerAccount",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
    )
    customer = models.ForeignKey(
        "inventory.Customer",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ecommerce_orders",
    )
    branch = models.ForeignKey(
        "branch.Branch",
        on_delete=models.PROTECT,
        related_name="ecommerce_orders",
    )
    status = models.CharField(
        max_length=32, choices=STATUS_CHOICES, default=STATUS_PENDING_PAYMENT
    )
    payment_method = models.CharField(max_length=30, choices=PAYMENT_CHOICES)
    currency = models.CharField(max_length=10, default="USD")
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    discount_total = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0")
    )
    coupon_code = models.CharField(max_length=50, blank=True, default="")
    shipping_method_name = models.CharField(max_length=120, blank=True, default="")
    tax_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    delivery_fee = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0")
    )
    extra_fee_total = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0")
    )
    grand_total = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0")
    )
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True, default="")
    shipping_snapshot = models.JSONField(default=dict, blank=True)
    payment_transaction = models.ForeignKey(
        "billing.PaymentTransaction",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ecommerce_orders",
    )
    stock_released_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    fulfilled_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "expires_at"], name="idx_ecom_order_expiry"),
            models.Index(fields=["branch", "-created_at"], name="idx_ecom_order_branch_dt"),
            models.Index(fields=["account", "-created_at"], name="idx_ecom_order_acct_dt"),
        ]


class EcommerceOrderLine(BaseModel):
    order = models.ForeignKey(
        EcommerceOrder, on_delete=models.CASCADE, related_name="lines"
    )
    product = models.ForeignKey(
        "inventory.Product",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    variant = models.ForeignKey(
        "inventory.ProductVariant",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    product_package = models.ForeignKey(
        "inventory.ProductPackage",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    sku = models.CharField(max_length=100)
    name = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    line_total = models.DecimalField(max_digits=12, decimal_places=2)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))

    class Meta:
        ordering = ["created_at"]


class OrderStatusEvent(BaseModel):
    order = models.ForeignKey(
        EcommerceOrder, on_delete=models.CASCADE, related_name="events"
    )
    from_status = models.CharField(max_length=32, blank=True, default="")
    to_status = models.CharField(max_length=32)
    note = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["created_at"]


class StockReservation(BaseModel):
    STATUS_RESERVED = "reserved"
    STATUS_CONSUMED = "consumed"
    STATUS_RELEASED = "released"
    STATUS_CHOICES = [
        (STATUS_RESERVED, "Reserved"),
        (STATUS_CONSUMED, "Consumed"),
        (STATUS_RELEASED, "Released"),
    ]

    order = models.ForeignKey(
        EcommerceOrder, on_delete=models.CASCADE, related_name="reservations"
    )
    stock_level = models.ForeignKey(
        "inventory.StockLevel",
        on_delete=models.PROTECT,
        related_name="ecommerce_reservations",
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_RESERVED
    )
    expires_at = models.DateTimeField()
    released_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]


class ManualPaymentSubmission(BaseModel):
    """Manual mobile banking proof (e.g. bKash Personal Send Money) attached to an order."""

    STATUS_PENDING = "pending_verification"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending verification"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
    ]

    order = models.OneToOneField(
        EcommerceOrder, on_delete=models.CASCADE, related_name="manual_payment"
    )
    provider = models.CharField(max_length=40, default="bkash_personal")
    receiver_number = models.CharField(max_length=30)
    sender_number = models.CharField(max_length=30)
    trx_id = models.CharField(max_length=80, db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    extra_charge_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    status = models.CharField(
        max_length=30, choices=STATUS_CHOICES, default=STATUS_PENDING
    )
    verified_by_id = models.UUIDField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    note = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.provider}:{self.trx_id} ({self.status})"


class CourierShipment(BaseModel):
    """Third-party courier consignment linked to an ecommerce order (SteadFast / Pathao)."""

    PROVIDER_STEADFAST = "steadfast_courier"
    PROVIDER_PATHAO = "pathao_courier"
    PROVIDER_CHOICES = [
        (PROVIDER_STEADFAST, "SteadFast Courier"),
        (PROVIDER_PATHAO, "Pathao Courier"),
    ]

    order = models.ForeignKey(
        EcommerceOrder, on_delete=models.CASCADE, related_name="courier_shipments"
    )
    provider = models.CharField(max_length=40, choices=PROVIDER_CHOICES)
    consignment_id = models.CharField(max_length=120, db_index=True)
    tracking_code = models.CharField(
        max_length=120, blank=True, default="", db_index=True
    )
    merchant_order_id = models.CharField(max_length=120, blank=True, default="")
    status = models.CharField(max_length=60, default="in_review")
    cod_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    delivery_fee = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    recipient_snapshot = models.JSONField(default=dict, blank=True)
    request_payload = models.JSONField(default=dict, blank=True)
    response_payload = models.JSONField(default=dict, blank=True)
    events = models.JSONField(default=list, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["provider", "consignment_id"], name="idx_courier_prov_cid"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.provider}:{self.consignment_id} ({self.status})"
