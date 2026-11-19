from rest_framework import serializers

from apps.billing.models import PaymentGateway, TenantPaymentGateway


class PaymentGatewaySerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentGateway
        fields = [
            "id",
            "slug",
            "name",
            "credential_schema",
            "is_enabled_for_tenants",
            "is_default_for_subscriptions",
            "is_sandbox",
            "sort_order",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
        extra_kwargs = {"platform_credentials": {"write_only": True}}


class PaymentGatewayWriteSerializer(PaymentGatewaySerializer):
    class Meta(PaymentGatewaySerializer.Meta):
        fields = PaymentGatewaySerializer.Meta.fields + ["platform_credentials"]


class TenantPaymentGatewaySerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantPaymentGateway
        fields = [
            "id",
            "gateway_slug",
            "is_sandbox",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class TenantPaymentGatewayWriteSerializer(TenantPaymentGatewaySerializer):
    credentials = serializers.JSONField(write_only=True)
    # The view upserts on the slug from the URL (`update_or_create`), so the
    # serializer must not treat it as input. Left writable, the model-derived
    # UniqueValidator rejected any slug that already existed, which made the
    # endpoint write-once: rotating saved credentials always answered
    # 400 "tenant payment gateway with this gateway slug already exists".
    gateway_slug = serializers.CharField(read_only=True)

    class Meta(TenantPaymentGatewaySerializer.Meta):
        fields = TenantPaymentGatewaySerializer.Meta.fields + ["credentials"]
        read_only_fields = TenantPaymentGatewaySerializer.Meta.read_only_fields + [
            "gateway_slug"
        ]
