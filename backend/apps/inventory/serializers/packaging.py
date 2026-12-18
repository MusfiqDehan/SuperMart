from decimal import Decimal

from rest_framework import serializers

from apps.inventory.models import LabelPreset, ProductPackage, ScanProfile
from apps.inventory.services.barcode import BarcodeAssignmentService


class ProductPackageSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    effective_selling_type = serializers.CharField(read_only=True)

    class Meta:
        model = ProductPackage
        fields = [
            "id",
            "name",
            "sku",
            "barcode",
            "product",
            "product_name",
            "variant",
            "unit_quantity",
            "package_type",
            "selling_type",
            "effective_selling_type",
            "barcode_symbology",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_barcode(self, value: str) -> str:
        barcode = (value or "").strip()
        if not barcode:
            return barcode
        exclude = {}
        if self.instance:
            exclude["package"] = self.instance.pk
        BarcodeAssignmentService.validate_unique(barcode, exclude=exclude)
        return barcode


class AssignPackageBarcodeSerializer(serializers.Serializer):
    barcode = serializers.CharField(required=False, allow_blank=True)


class LabelPresetSerializer(serializers.ModelSerializer):
    class Meta:
        model = LabelPreset
        fields = [
            "id",
            "name",
            "code_type",
            "width_mm",
            "height_mm",
            "symbology",
            "is_system",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "is_system"]


class ScanProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScanProfile
        fields = [
            "id",
            "name",
            "print_fields",
            "scan_fields",
            "qr_payload_mode",
            "public_base_url",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class LabelBatchItemSerializer(serializers.Serializer):
    entity_type = serializers.ChoiceField(choices=["product", "variant", "package"])
    entity_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, max_value=500, default=1)


class LabelSizeSerializer(serializers.Serializer):
    width_mm = serializers.DecimalField(
        max_digits=8,
        decimal_places=2,
        min_value=Decimal("20"),
        max_value=Decimal("420"),
    )
    height_mm = serializers.DecimalField(
        max_digits=8,
        decimal_places=2,
        min_value=Decimal("15"),
        max_value=Decimal("420"),
    )
    symbology = serializers.ChoiceField(
        choices=[
            LabelPreset.SYMB_CODE128,
            LabelPreset.SYMB_EAN13,
            LabelPreset.SYMB_UPCA,
        ],
        required=False,
    )


class _LabelRequestMixin:
    def validate(self, attrs):
        preset_id = attrs.get("preset_id")
        label_size = attrs.get("label_size")
        if bool(preset_id) == bool(label_size):
            raise serializers.ValidationError(
                "Provide exactly one of preset_id or label_size."
            )
        if label_size and not attrs.get("code_type"):
            raise serializers.ValidationError(
                "code_type is required when label_size is provided."
            )
        return attrs


class LabelBatchRequestSerializer(_LabelRequestMixin, serializers.Serializer):
    branch_id = serializers.UUIDField(required=False, allow_null=True)
    warehouse_id = serializers.UUIDField(required=False, allow_null=True)
    preset_id = serializers.UUIDField(required=False, allow_null=True)
    label_size = LabelSizeSerializer(required=False)
    code_type = serializers.ChoiceField(
        choices=[LabelPreset.CODE_BARCODE, LabelPreset.CODE_QRCODE],
        required=False,
    )
    scan_profile_id = serializers.UUIDField(required=False, allow_null=True)
    print_fields = serializers.DictField(
        child=serializers.BooleanField(),
        required=False,
    )
    items = LabelBatchItemSerializer(many=True, min_length=1, max_length=100)
    format = serializers.ChoiceField(choices=["png"], default="png")

    def validate(self, attrs):
        attrs = super().validate(attrs)
        total_labels = sum(int(item.get("quantity", 1)) for item in attrs.get("items", []))
        if total_labels > 1000:
            raise serializers.ValidationError(
                "Total label quantity in a single batch cannot exceed 1000."
            )
        return attrs


class LabelPreviewRequestSerializer(_LabelRequestMixin, serializers.Serializer):
    branch_id = serializers.UUIDField(required=False, allow_null=True)
    warehouse_id = serializers.UUIDField(required=False, allow_null=True)
    preset_id = serializers.UUIDField(required=False, allow_null=True)
    label_size = LabelSizeSerializer(required=False)
    code_type = serializers.ChoiceField(
        choices=[LabelPreset.CODE_BARCODE, LabelPreset.CODE_QRCODE],
        required=False,
    )
    scan_profile_id = serializers.UUIDField(required=False, allow_null=True)
    print_fields = serializers.DictField(
        child=serializers.BooleanField(),
        required=False,
    )
    entity_type = serializers.ChoiceField(choices=["product", "variant", "package"])
    entity_id = serializers.UUIDField()


class LabelOutputSerializer(serializers.Serializer):
    entity_type = serializers.CharField()
    entity_id = serializers.CharField()
    encoded_value = serializers.CharField()
    image_base64 = serializers.CharField()
    print_fields = serializers.DictField()
    scan_payload = serializers.DictField()


class BarcodeAssignRequestSerializer(serializers.Serializer):
    product_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        default=list,
    )


class BarcodeRenderRequestSerializer(serializers.Serializer):
    code = serializers.CharField()
    symbology = serializers.ChoiceField(
        choices=["code128", "ean13", "upca"],
        default="code128",
        required=False,
    )
    exclude_product_id = serializers.UUIDField(required=False, allow_null=True)
    exclude_variant_id = serializers.UUIDField(required=False, allow_null=True)


class BarcodeGenerateRequestSerializer(serializers.Serializer):
    symbology = serializers.ChoiceField(
        choices=["code128", "ean13", "upca"],
        default="code128",
        required=False,
    )
    prefix = serializers.CharField(required=False, allow_blank=True, default="PRD")


class BarcodeImageResponseSerializer(serializers.Serializer):
    barcode = serializers.CharField()
    symbology = serializers.CharField()
    image_base64 = serializers.CharField()


class BarcodeResolveResponseSerializer(serializers.Serializer):
    entity_type = serializers.CharField()
    product_id = serializers.CharField()
    variant_id = serializers.CharField(allow_null=True)
    package_id = serializers.CharField(allow_null=True)
    barcode = serializers.CharField()
    name = serializers.CharField()
    sku = serializers.CharField()
    price = serializers.CharField()
    unit_quantity = serializers.IntegerField()
    available_stock = serializers.CharField()
    scan_payload = serializers.DictField()


class PublicScanResponseSerializer(serializers.Serializer):
    entity_type = serializers.CharField()
    details = serializers.DictField()
