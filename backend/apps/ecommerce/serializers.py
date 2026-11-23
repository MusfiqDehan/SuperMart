from rest_framework import serializers

from apps.ecommerce.models import (
    CartItem,
    CustomerAddress,
    EcommerceOrder,
    ProductReview,
    StorefrontSettings,
)


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerAddress
        fields = [
            "id",
            "label",
            "full_name",
            "phone",
            "line1",
            "line2",
            "city",
            "region",
            "postal_code",
            "country",
            "is_default",
        ]
        read_only_fields = ["id"]


class CartItemWriteSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    variant_id = serializers.UUIDField(required=False, allow_null=True)
    package_id = serializers.UUIDField(required=False, allow_null=True)
    quantity = serializers.DecimalField(max_digits=14, decimal_places=3)


class CheckoutSerializer(serializers.Serializer):
    payment_method = serializers.ChoiceField(choices=["cod", "sslcommerz"])
    email = serializers.EmailField()
    phone = serializers.CharField(required=False, allow_blank=True, default="")
    shipping = serializers.DictField()
    idempotency_key = serializers.CharField(max_length=80)
    guest_register_password = serializers.CharField(
        required=False, allow_blank=True, default=""
    )


class ReviewWriteSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    rating = serializers.IntegerField(min_value=1, max_value=5)
    title = serializers.CharField(required=False, allow_blank=True, default="")
    body = serializers.CharField(required=False, allow_blank=True, default="")
    order_id = serializers.UUIDField(required=False, allow_null=True)


class StorefrontSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = StorefrontSettings
        fields = [
            "enabled",
            "guest_checkout_enabled",
            "accounts_enabled",
            "reviews_enabled",
            "cod_enabled",
            "sslcommerz_enabled",
            "flat_delivery_fee",
            "reservation_timeout_minutes",
            "default_branch",
            "announcement",
            "commerce_cta_label",
            "commerce_cta_url",
            "section_visibility",
            "section_order",
            "featured_category_ids",
            "featured_product_ids",
        ]


class OrderTrackingLinkMixin:
    def get_tracking_path(self, obj):
        from apps.ecommerce.services.tracking import order_tracking_path
        return order_tracking_path(obj)


class AdminOrderSerializer(OrderTrackingLinkMixin, serializers.ModelSerializer):
    tracking_path = serializers.SerializerMethodField()

    class Meta:
        model = EcommerceOrder
        fields = [
            "id",
            "order_number",
            "status",
            "payment_method",
            "email",
            "phone",
            "currency",
            "subtotal",
            "tax_total",
            "delivery_fee",
            "grand_total",
            "shipping_snapshot",
            "created_at",
            "confirmed_at",
            "fulfilled_at",
            "tracking_path",
        ]
        read_only_fields = fields


class AdminReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductReview
        fields = [
            "id",
            "product",
            "account",
            "rating",
            "title",
            "body",
            "is_verified_purchase",
            "status",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "product",
            "account",
            "rating",
            "title",
            "body",
            "is_verified_purchase",
            "created_at",
        ]


class StorefrontOrderSerializer(OrderTrackingLinkMixin, serializers.ModelSerializer):
    """Customer-safe order snapshot; never expose internal notes or access secrets."""
    tracking_path = serializers.SerializerMethodField()
    lines = serializers.SerializerMethodField()
    events = serializers.SerializerMethodField()

    class Meta:
        model = EcommerceOrder
        fields = ["id", "order_number", "status", "currency", "payment_method",
                  "subtotal", "tax_total", "delivery_fee", "grand_total",
                  "created_at", "updated_at", "shipping_snapshot", "lines", "events", "tracking_path"]

    def get_lines(self, obj):
        return [{"id": str(line.id), "name": line.name, "sku": line.sku,
                 "quantity": str(line.quantity), "unit_price": str(line.unit_price),
                 "line_total": str(line.line_total)} for line in obj.lines.all()]

    def get_events(self, obj):
        return [{"id": str(event.id), "status": event.to_status,
                 "created_at": event.created_at.isoformat()} for event in obj.events.all()]
