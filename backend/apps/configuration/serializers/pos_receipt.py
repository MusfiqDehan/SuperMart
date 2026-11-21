from __future__ import annotations

from rest_framework import serializers

from apps.configuration.models import (
    POSCheckoutReceiptBranchConfig,
    POSCheckoutReceiptConfig,
    POSReceiptPrinterDevice,
)
from apps.configuration.services.pos_receipt import (
    RECEIPT_FIELD_CATALOG,
    ReceiptService,
)
from apps.configuration.constants import RECEIPT_OUTPUT_CATALOG


class POSCheckoutReceiptConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = POSCheckoutReceiptConfig
        fields = [
            "enabled_fields",
            "return_policy_text",
            "header_text",
            "footer_text",
            "default_output_channel",
            "default_formatter",
            "enabled_outputs",
            "paper_profile",
            "printer_settings",
        ]


class POSCheckoutReceiptBranchConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = POSCheckoutReceiptBranchConfig
        fields = POSCheckoutReceiptConfigSerializer.Meta.fields


class POSReceiptPrinterDeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = POSReceiptPrinterDevice
        fields = [
            "id",
            "branch",
            "name",
            "device_key",
            "output_channel",
            "formatter",
            "paper_profile",
            "settings",
            "connection_config",
            "is_default",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class ReceiptFieldCatalogEntrySerializer(serializers.Serializer):
    key = serializers.CharField()
    label = serializers.CharField()
    group = serializers.CharField()
    default = serializers.BooleanField()


class ReceiptOutputCatalogEntrySerializer(serializers.Serializer):
    key = serializers.CharField()
    label = serializers.CharField()
    default_formatter = serializers.CharField()
    default = serializers.BooleanField()


class POSCheckoutReceiptConfigResponseSerializer(serializers.Serializer):
    available_fields = ReceiptFieldCatalogEntrySerializer(many=True)
    available_outputs = ReceiptOutputCatalogEntrySerializer(many=True)
    enabled_fields = serializers.DictField(child=serializers.BooleanField())
    enabled_outputs = serializers.DictField(child=serializers.BooleanField())
    return_policy_text = serializers.CharField()
    header_text = serializers.CharField()
    footer_text = serializers.CharField()
    default_output_channel = serializers.CharField()
    default_formatter = serializers.CharField()
    paper_profile = serializers.CharField()
    printer_settings = serializers.DictField()
    printer_devices = serializers.ListField(child=serializers.DictField())
    branch_id = serializers.UUIDField(allow_null=True)


class POSCheckoutReceiptPatchSerializer(serializers.Serializer):
    enabled_fields = serializers.DictField(
        child=serializers.BooleanField(),
        required=False,
    )
    enabled_outputs = serializers.DictField(
        child=serializers.BooleanField(),
        required=False,
    )
    return_policy_text = serializers.CharField(required=False, allow_blank=True)
    header_text = serializers.CharField(required=False, allow_blank=True)
    footer_text = serializers.CharField(required=False, allow_blank=True)
    default_output_channel = serializers.CharField(required=False)
    default_formatter = serializers.CharField(required=False)
    paper_profile = serializers.CharField(required=False)
    printer_settings = serializers.DictField(required=False)

    def validate_enabled_fields(self, value: dict[str, bool]) -> dict[str, bool]:
        valid_keys = {item["key"] for item in RECEIPT_FIELD_CATALOG}
        unknown = set(value.keys()) - valid_keys
        if unknown:
            raise serializers.ValidationError(
                f"Unknown receipt field keys: {', '.join(sorted(unknown))}"
            )
        return value

    def validate_enabled_outputs(self, value: dict[str, bool]) -> dict[str, bool]:
        valid_keys = {item["key"] for item in RECEIPT_OUTPUT_CATALOG}
        unknown = set(value.keys()) - valid_keys
        if unknown:
            raise serializers.ValidationError(
                f"Unknown output channel keys: {', '.join(sorted(unknown))}"
            )
        return value


class ReceiptLineSerializer(serializers.Serializer):
    serial = serializers.IntegerField(required=False)
    item = serializers.CharField(required=False)
    sku = serializers.CharField(required=False)
    barcode = serializers.CharField(required=False)
    quantity = serializers.CharField(required=False)
    unit_price = serializers.CharField(required=False)
    discount = serializers.CharField(required=False)
    line_total = serializers.CharField(required=False)
    warranty = serializers.DictField(required=False)


class ReceiptQRCodeSerializer(serializers.Serializer):
    line_index = serializers.IntegerField()
    payload = serializers.CharField()
    image_base64 = serializers.CharField()


class POSCheckoutReceiptPayloadSerializer(serializers.Serializer):
    format = serializers.CharField()
    sale_id = serializers.CharField(required=False)
    ref_number = serializers.CharField(required=False)
    enabled_fields = serializers.DictField(child=serializers.BooleanField())
    store = serializers.DictField(required=False)
    header = serializers.DictField(required=False)
    footer = serializers.DictField(required=False)
    transaction = serializers.DictField(required=False)
    branch = serializers.DictField(required=False)
    warehouse = serializers.DictField(required=False)
    customer = serializers.DictField(required=False)
    staff = serializers.DictField(required=False)
    lines = ReceiptLineSerializer(many=True, required=False)
    totals = serializers.DictField(required=False)
    payments = serializers.ListField(child=serializers.DictField(), required=False)
    discounts = serializers.DictField(required=False)
    loyalty = serializers.DictField(required=False)
    policies = serializers.DictField(required=False)
    barcode = serializers.DictField(required=False)
    qr_codes = ReceiptQRCodeSerializer(many=True, required=False)
    receipt_qr = serializers.DictField(required=False)


class ReceiptRenderPreviewSerializer(serializers.Serializer):
    output_channel = serializers.CharField()
    formatter = serializers.CharField()
    content_type = serializers.CharField()
    filename = serializers.CharField()
    body = serializers.CharField(allow_null=True)
    body_base64 = serializers.CharField(allow_null=True)


class POSCheckoutWithReceiptResponseSerializer(serializers.Serializer):
    """Documents checkout response with embedded receipt."""

    def to_representation(self, instance):
        from apps.inventory.serializers.promotions import SaleSerializer

        data = SaleSerializer(instance).data
        bundle = ReceiptService.build_checkout_receipt_bundle(instance)
        data.update(bundle)
        return data
