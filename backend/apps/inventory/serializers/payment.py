"""Serializers for POS payment methods, configuration, and POS customers."""

from rest_framework import serializers

from apps.inventory.models import (
    Customer,
    PaymentMethod,
    POSBranchConfig,
    POSConfig,
)


class PaymentMethodSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentMethod
        fields = [
            "id",
            "code",
            "label",
            "icon",
            "color",
            "modal_target",
            "width",
            "gateway_slug",
            "config_schema",
            "config",
            "is_active",
            "sort_order",
            "branch",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class POSConfigSerializer(serializers.ModelSerializer):
    """Effective merged POS config (branch override fields win over base)."""

    class Meta:
        model = POSConfig
        fields = [
            "tax_rate",
            "tax_enabled",
            "currency",
            "loyalty_enabled",
            "points_per_discount_percent",
            "max_loyalty_discount_percent",
            "points_per_currency_unit",
            "min_subtotal_to_earn_points",
            "low_stock_threshold",
            "scan_sound_enabled",
        ]


class POSBranchConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = POSBranchConfig
        fields = [
            "branch",
            "tax_rate",
            "tax_enabled",
            "currency",
            "loyalty_enabled",
            "points_per_discount_percent",
            "max_loyalty_discount_percent",
            "points_per_currency_unit",
            "min_subtotal_to_earn_points",
            "low_stock_threshold",
            "scan_sound_enabled",
        ]
        read_only_fields = ["branch"]


class POSCustomerSerializer(serializers.ModelSerializer):
    points = serializers.SerializerMethodField()

    class Meta:
        model = Customer
        fields = [
            "id",
            "name",
            "email",
            "phone",
            "branch",
            "points",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "points", "created_at", "updated_at"]

    def get_points(self, obj: Customer) -> int:
        account = getattr(obj, "loyalty_account", None)
        if account is None:
            return 0
        return account.points_balance
