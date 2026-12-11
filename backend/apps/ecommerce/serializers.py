from rest_framework import serializers

from apps.ecommerce.models import (
    CartItem,
    CustomerAddress,
    EcommerceOrder,
    ProductReview,
    ShippingMethod,
    StorefrontNavigation,
    StorefrontPage,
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
    coupon_code = serializers.CharField(required=False, allow_blank=True, default="")
    shipping_method_id = serializers.UUIDField(required=False, allow_null=True)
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
    favicon = serializers.SerializerMethodField()
    social_cover = serializers.SerializerMethodField()

    class Meta:
        model = StorefrontSettings
        fields = [
            "enabled",
            "active_theme",
            "draft_config",
            "published_config",
            "favicon",
            "social_cover",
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

    def get_favicon(self, obj):
        from shared.services.asset_attachment import serialize_asset_summary

        return serialize_asset_summary(obj.get_favicon_asset())

    def get_social_cover(self, obj):
        from shared.services.asset_attachment import serialize_asset_summary

        return serialize_asset_summary(obj.get_social_cover_asset())


class StorefrontPageSerializer(serializers.ModelSerializer):
    class Meta:
        model = StorefrontPage
        fields = [
            "id",
            "title",
            "slug",
            "content",
            "meta_title",
            "meta_description",
            "is_published",
            "sort_order",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class StorefrontNavigationSerializer(serializers.ModelSerializer):
    class Meta:
        model = StorefrontNavigation
        fields = ["id", "location", "items", "updated_at"]
        read_only_fields = ["id", "updated_at"]


class ShippingMethodSerializer(serializers.ModelSerializer):
    branch_name = serializers.CharField(
        source="branch.name", read_only=True, default=""
    )

    class Meta:
        model = ShippingMethod
        fields = [
            "id",
            "name",
            "code",
            "method_type",
            "description",
            "price",
            "free_above",
            "estimated_days",
            "branch",
            "branch_name",
            "is_active",
            "sort_order",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "branch_name", "created_at", "updated_at"]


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
            "discount_total",
            "coupon_code",
            "shipping_method_name",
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


class AdminOrderDetailSerializer(AdminOrderSerializer):
    lines = serializers.SerializerMethodField()
    events = serializers.SerializerMethodField()
    payment_status = serializers.SerializerMethodField()

    class Meta(AdminOrderSerializer.Meta):
        fields = AdminOrderSerializer.Meta.fields + [
            "notes",
            "lines",
            "events",
            "payment_status",
        ]
        read_only_fields = fields

    def get_lines(self, obj):
        return [
            {
                "id": str(line.id),
                "product_id": str(line.product_id) if line.product_id else None,
                "name": line.name,
                "sku": line.sku,
                "quantity": str(line.quantity),
                "unit_price": str(line.unit_price),
                "line_total": str(line.line_total),
                "tax_amount": str(line.tax_amount),
            }
            for line in obj.lines.all()
        ]

    def get_events(self, obj):
        return [
            {
                "id": str(ev.id),
                "from_status": ev.from_status,
                "status": ev.to_status,
                "note": ev.note,
                "created_at": ev.created_at.isoformat(),
            }
            for ev in obj.events.all()
        ]

    def get_payment_status(self, obj):
        if obj.payment_transaction_id:
            return obj.payment_transaction.status
        return "paid" if obj.status in {EcommerceOrder.STATUS_CONFIRMED, EcommerceOrder.STATUS_FULFILLING, EcommerceOrder.STATUS_FULFILLED} else "pending"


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
        fields = [
            "id",
            "order_number",
            "status",
            "currency",
            "payment_method",
            "subtotal",
            "discount_total",
            "coupon_code",
            "shipping_method_name",
            "tax_total",
            "delivery_fee",
            "grand_total",
            "created_at",
            "updated_at",
            "shipping_snapshot",
            "lines",
            "events",
            "tracking_path",
        ]

    def get_lines(self, obj):
        return [{"id": str(line.id), "name": line.name, "sku": line.sku,
                 "quantity": str(line.quantity), "unit_price": str(line.unit_price),
                 "line_total": str(line.line_total)} for line in obj.lines.all()]

    def get_events(self, obj):
        return [{"id": str(event.id), "status": event.to_status,
                 "created_at": event.created_at.isoformat()} for event in obj.events.all()]
