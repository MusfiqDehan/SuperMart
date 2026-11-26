"""OpenAPI serializers for inventory APIView request/response documentation."""

from __future__ import annotations

from rest_framework import serializers

from apps.inventory.serializers.catalog import ProductSerializer
from apps.inventory.serializers.procurement import (
    GoodsReceiptCreateSerializer,
    GoodsReceiptSerializer,
)
from apps.inventory.serializers.promotions import (
    CouponSerializer,
    GiftVoucherSerializer,
    LoyaltyAccountSerializer,
    SaleSerializer,
)
from apps.inventory.serializers.stock import StockMovementSerializer

__all__ = [
    "CouponValidateRequestSerializer",
    "CouponValidateResponseSerializer",
    "DashboardLowStockItemSerializer",
    "DashboardPendingActionsSerializer",
    "DashboardSummarySerializer",
    "GiftVoucherValidateRequestSerializer",
    "GiftVoucherValidateResponseSerializer",
    "GoodsReceiptCreateSerializer",
    "GoodsReceiptSerializer",
    "LoyaltyPointsPatchSerializer",
    "LowStockProductRowSerializer",
    "POSCartLineInputSerializer",
    "POSCartValidateRequestSerializer",
    "POSCartValidateResponseSerializer",
    "POSCartValidatedLineSerializer",
    "POSCheckoutRequestSerializer",
    "POSPaymentInputSerializer",
    "POSProductRowSerializer",
    "POSCategoryCountsResponseSerializer",
    "ProductSerializer",
    "ReplenishmentOptionSerializer",
    "SaleSerializer",
    "StockMovementSerializer",
    "LoyaltyAccountSerializer",
]


class DashboardSummarySerializer(serializers.Serializer):
    scope = serializers.CharField()
    branch_id = serializers.CharField(allow_null=True)
    warehouse_id = serializers.CharField(allow_null=True)
    total_sales = serializers.CharField()
    order_count = serializers.IntegerField()
    total_stock_quantity = serializers.CharField()
    stock_sku_count = serializers.IntegerField()
    low_stock_count = serializers.IntegerField()
    product_count = serializers.IntegerField()
    branch_count = serializers.IntegerField()
    warehouse_count = serializers.IntegerField()


class DashboardLowStockItemSerializer(serializers.Serializer):
    id = serializers.CharField()
    product_sku = serializers.CharField()
    product_name = serializers.CharField()
    quantity = serializers.CharField()
    qty_alert = serializers.CharField()
    branch_id = serializers.CharField(allow_null=True)
    warehouse_id = serializers.CharField(allow_null=True)


class DashboardPendingActionsSerializer(serializers.Serializer):
    pending_transfers = serializers.IntegerField()
    pending_requests = serializers.IntegerField()
    pending_purchase_orders = serializers.IntegerField()


class DashboardSalesOverviewSerializer(serializers.Serializer):
    total_sales = serializers.CharField()
    order_count = serializers.IntegerField()
    avg_order_value = serializers.CharField()
    weekly_sales = serializers.CharField()
    weekly_order_count = serializers.IntegerField()
    weekly_change_pct = serializers.CharField(allow_null=True)
    items_sold = serializers.CharField()


class DashboardRecentSaleSerializer(serializers.Serializer):
    id = serializers.CharField()
    ref_number = serializers.CharField()
    customer_name = serializers.CharField()
    cashier_name = serializers.CharField()
    branch_name = serializers.CharField()
    status = serializers.CharField()
    total = serializers.CharField()
    created_at = serializers.CharField()
    product_name = serializers.CharField()
    product_image = serializers.CharField()
    category_name = serializers.CharField()
    payment_method = serializers.CharField()


class DashboardTopProductSerializer(serializers.Serializer):
    product_id = serializers.CharField()
    product_name = serializers.CharField()
    product_sku = serializers.CharField()
    image = serializers.CharField()
    price = serializers.CharField()
    quantity_sold = serializers.CharField()
    revenue = serializers.CharField()


class DashboardSalesTrendPointSerializer(serializers.Serializer):
    label = serializers.CharField()
    period_key = serializers.CharField()
    total = serializers.CharField()
    order_count = serializers.IntegerField()


class DashboardSalesInsightsSerializer(serializers.Serializer):
    overview = DashboardSalesOverviewSerializer()
    recent_sales = DashboardRecentSaleSerializer(many=True)
    top_products = DashboardTopProductSerializer(many=True)
    sales_trend = DashboardSalesTrendPointSerializer(many=True)


class POSProductRowSerializer(serializers.Serializer):
    id = serializers.CharField()
    name = serializers.CharField()
    sku = serializers.CharField()
    barcode = serializers.CharField(allow_blank=True)
    price = serializers.CharField()
    available_stock = serializers.CharField()
    category_id = serializers.CharField(allow_null=True)
    category_name = serializers.CharField(allow_blank=True)
    image = serializers.CharField(allow_blank=True)
    tax_type = serializers.CharField()
    unit_name = serializers.CharField(allow_blank=True)
    selling_type = serializers.CharField()
    entity_type = serializers.CharField(required=False, allow_blank=True)
    variant_id = serializers.CharField(required=False, allow_null=True)
    package_id = serializers.CharField(required=False, allow_null=True)
    unit_quantity = serializers.IntegerField(required=False)


class POSCategoryCountsResponseSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    by_category = serializers.DictField(child=serializers.IntegerField())


class POSCartLineInputSerializer(serializers.Serializer):
    product = serializers.UUIDField()
    variant = serializers.UUIDField(required=False, allow_null=True)
    package = serializers.UUIDField(required=False, allow_null=True)
    quantity = serializers.DecimalField(
        max_digits=12, decimal_places=3, required=False, default=1
    )
    unit_price = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False
    )


class POSCartValidateRequestSerializer(serializers.Serializer):
    branch = serializers.UUIDField()
    lines = POSCartLineInputSerializer(many=True)
    coupon_code = serializers.CharField(required=False, allow_blank=True)
    voucher_code = serializers.CharField(required=False, allow_blank=True)


class POSCartValidatedLineSerializer(serializers.Serializer):
    product_id = serializers.CharField()
    variant_id = serializers.CharField(allow_null=True)
    package_id = serializers.CharField(allow_null=True, required=False)
    quantity = serializers.CharField()
    unit_price = serializers.CharField()
    line_total = serializers.CharField()
    available_stock = serializers.CharField()
    sufficient_stock = serializers.BooleanField()


class POSCartValidateResponseSerializer(serializers.Serializer):
    lines = POSCartValidatedLineSerializer(many=True)
    subtotal = serializers.CharField()
    discount = serializers.CharField()
    total = serializers.CharField()


class POSPaymentInputSerializer(serializers.Serializer):
    method = serializers.CharField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    reference = serializers.CharField(required=False, allow_blank=True, default="")


class POSCheckoutRequestSerializer(serializers.Serializer):
    branch = serializers.UUIDField()
    customer = serializers.UUIDField(required=False, allow_null=True)
    lines = POSCartLineInputSerializer(many=True)
    payments = POSPaymentInputSerializer(many=True)
    coupon_code = serializers.CharField(required=False, allow_blank=True)
    voucher_code = serializers.CharField(required=False, allow_blank=True)
    loyalty_points = serializers.IntegerField(required=False, default=0)
    idempotency_key = serializers.CharField(required=True, allow_blank=False)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class LoyaltyPointsPatchSerializer(serializers.Serializer):
    points_balance = serializers.IntegerField(required=False)


class CouponValidateRequestSerializer(serializers.Serializer):
    code = serializers.CharField()


class CouponValidateResponseSerializer(serializers.Serializer):
    coupon = CouponSerializer()
    discount = serializers.CharField()


class GiftVoucherValidateRequestSerializer(serializers.Serializer):
    code = serializers.CharField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, default=0)


class GiftVoucherValidateResponseSerializer(serializers.Serializer):
    voucher = GiftVoucherSerializer()
    applicable_amount = serializers.CharField()


class LowStockProductRowSerializer(serializers.Serializer):
    product_id = serializers.CharField()
    product_sku = serializers.CharField()
    product_name = serializers.CharField()
    quantity = serializers.CharField()
    qty_alert = serializers.CharField()
    branch_id = serializers.CharField(allow_null=True)
    warehouse_id = serializers.CharField(allow_null=True)


class ReplenishmentOptionSerializer(serializers.Serializer):
    source_type = serializers.CharField()
    source_id = serializers.CharField()
    source_name = serializers.CharField()
    quantity = serializers.CharField()
    priority = serializers.IntegerField()
    is_central = serializers.BooleanField(required=False)
