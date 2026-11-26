from rest_framework import serializers


class CashRegisterMovementSerializer(serializers.Serializer):
    id = serializers.CharField()
    movement_type = serializers.CharField()
    amount = serializers.CharField()
    balance_after = serializers.CharField()
    note = serializers.CharField()
    sale_ref = serializers.CharField(allow_null=True)
    created_at = serializers.CharField()


class CashRegisterStatusSerializer(serializers.Serializer):
    branch_id = serializers.CharField()
    balance = serializers.CharField()
    opening_float = serializers.CharField()
    is_open = serializers.BooleanField()
    opened_at = serializers.CharField(allow_null=True)
    cash_sales_today = serializers.CharField()
    recent_movements = CashRegisterMovementSerializer(many=True)


class CashRegisterOpenSerializer(serializers.Serializer):
    branch = serializers.UUIDField()
    opening_float = serializers.DecimalField(max_digits=14, decimal_places=2)


class CashRegisterMovementRequestSerializer(serializers.Serializer):
    branch = serializers.UUIDField()
    movement_type = serializers.ChoiceField(choices=["cash_in", "cash_out"])
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    note = serializers.CharField(required=False, allow_blank=True, default="")
