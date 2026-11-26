from rest_framework import serializers


class PosTodaySummarySerializer(serializers.Serializer):
    branch_id = serializers.CharField()
    date = serializers.CharField()
    total_sales = serializers.CharField()
    transaction_count = serializers.IntegerField()
    items_sold = serializers.CharField()
    avg_order_value = serializers.CharField()
