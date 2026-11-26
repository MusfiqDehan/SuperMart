from rest_framework import serializers

from apps.inventory.models import (
    StockAdjustment,
    StockLevel,
    StockMovement,
    StockRequest,
    StockRequestLine,
    StockTransfer,
    StockTransferLine,
)
from apps.inventory.services.stock import StockService
from shared.responses.error_codes import ErrorCode
from shared.responses.exceptions import DomainAPIException
from shared.tenancy.helpers import (
    assert_user_branch_access,
    assert_user_warehouse_access,
)


def assert_actor_location_access(serializer, *, branch=None, warehouse=None):
    """Assert the requesting user may act on the given stock location(s).

    ``branch`` and ``warehouse`` are the mutually exclusive halves of a stock
    location. A user with only ``branch``-scoped roles must not be able to name
    another branch on a write payload, because ``get_queryset()`` only constrains
    reads — previously any holder of ``stock_adjustment:edit`` could adjust or
    transfer stock belonging to a branch they had no access to.

    Raises :class:`DomainAPIException` (403) on a foreign location, and 400 when
    no location is supplied at all.
    """
    request = serializer.context.get("request")
    user = getattr(request, "user", None)
    if user is None or not getattr(user, "is_authenticated", False):
        return
    if branch is None and warehouse is None:
        raise DomainAPIException(
            error_code=ErrorCode.VALIDATION_ERROR,
            user_message="A branch or warehouse must be supplied.",
            status_code=400,
        )
    if branch is not None:
        assert_user_branch_access(user, branch)
    if warehouse is not None:
        assert_user_warehouse_access(user, warehouse)


class StockLevelSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = StockLevel
        fields = [
            "id",
            "location_type",
            "branch",
            "warehouse",
            "product",
            "product_sku",
            "product_name",
            "variant",
            "quantity",
            "qty_alert",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "quantity", "created_at", "updated_at"]


class StockMovementSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockMovement
        fields = [
            "id",
            "stock_level",
            "movement_type",
            "quantity_delta",
            "reference_type",
            "reference_id",
            "performed_by",
            "notes",
            "created_at",
        ]
        read_only_fields = fields


class StockAdjustmentSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    branch_name = serializers.CharField(source="branch.name", read_only=True)
    warehouse_name = serializers.CharField(source="warehouse.name", read_only=True)
    responsible_person_name = serializers.SerializerMethodField()

    class Meta:
        model = StockAdjustment
        fields = [
            "id",
            "branch",
            "branch_name",
            "warehouse",
            "warehouse_name",
            "product",
            "product_name",
            "variant",
            "quantity_before",
            "quantity_after",
            "reason",
            "responsible_person",
            "responsible_person_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "quantity_before",
            "branch_name",
            "warehouse_name",
            "product_name",
            "responsible_person_name",
            "created_at",
            "updated_at",
        ]

    def get_responsible_person_name(self, obj) -> str:
        person = obj.responsible_person
        if person is None:
            return ""
        return getattr(person, "full_name", None) or getattr(person, "email", "") or ""

    def create(self, validated_data):
        branch = validated_data.get("branch")
        warehouse = validated_data.get("warehouse")
        product = validated_data["product"]
        variant = validated_data.get("variant")
        new_qty = validated_data["quantity_after"]
        user = self.context["request"].user

        # The queryset only constrains reads, so the write payload has to be
        # authorized here or any holder of stock_adjustment:edit could adjust
        # stock belonging to a branch or warehouse they cannot see.
        assert_actor_location_access(self, branch=branch, warehouse=warehouse)

        if branch:
            stock_level = StockService.get_or_create_branch_stock(
                branch=branch, product=product, variant=variant
            )
        else:
            stock_level = StockService.get_or_create_warehouse_stock(
                warehouse=warehouse, product=product, variant=variant
            )

        before = stock_level.quantity
        StockService.adjust(
            stock_level_id=stock_level.id,
            new_quantity=new_qty,
            performed_by=user,
        )
        return StockAdjustment.objects.create(
            branch=branch,
            warehouse=warehouse,
            product=product,
            variant=variant,
            quantity_before=before,
            quantity_after=new_qty,
            reason=validated_data.get("reason", ""),
            responsible_person=user,
        )


class StockTransferLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockTransferLine
        fields = [
            "id",
            "product",
            "variant",
            "quantity_requested",
            "quantity_approved",
            "quantity_received",
        ]
        read_only_fields = ["id", "quantity_approved", "quantity_received"]


class StockTransferSerializer(serializers.ModelSerializer):
    lines = StockTransferLineSerializer(many=True)
    source_branch_name = serializers.CharField(
        source="source_branch.name", read_only=True
    )
    source_warehouse_name = serializers.CharField(
        source="source_warehouse.name", read_only=True
    )
    target_branch_name = serializers.CharField(
        source="target_branch.name", read_only=True
    )
    target_warehouse_name = serializers.CharField(
        source="target_warehouse.name", read_only=True
    )
    requested_by_name = serializers.SerializerMethodField()
    line_count = serializers.SerializerMethodField()
    total_quantity_requested = serializers.SerializerMethodField()

    class Meta:
        model = StockTransfer
        fields = [
            "id",
            "transfer_type",
            "source_branch",
            "source_branch_name",
            "source_warehouse",
            "source_warehouse_name",
            "target_branch",
            "target_branch_name",
            "target_warehouse",
            "target_warehouse_name",
            "status",
            "ref_number",
            "notes",
            "requested_by",
            "requested_by_name",
            "lines",
            "line_count",
            "total_quantity_requested",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "ref_number",
            "requested_by",
            "requested_by_name",
            "source_branch_name",
            "source_warehouse_name",
            "target_branch_name",
            "target_warehouse_name",
            "line_count",
            "total_quantity_requested",
            "created_at",
            "updated_at",
        ]

    def get_requested_by_name(self, obj) -> str:
        user = obj.requested_by
        if user is None:
            return ""
        return getattr(user, "full_name", None) or getattr(user, "email", "") or ""

    def get_line_count(self, obj) -> int:
        if (
            hasattr(obj, "_prefetched_objects_cache")
            and "lines" in obj._prefetched_objects_cache
        ):
            return len(obj.lines.all())
        return obj.lines.count()

    def get_total_quantity_requested(self, obj) -> str:
        if (
            hasattr(obj, "_prefetched_objects_cache")
            and "lines" in obj._prefetched_objects_cache
        ):
            lines = obj.lines.all()
        else:
            lines = obj.lines.all()
        total = sum(line.quantity_requested for line in lines)
        return str(total)

    def create(self, validated_data):
        from apps.inventory.utils import generate_ref_number

        lines_data = validated_data.pop("lines")
        user = self.context["request"].user
        # A transfer is raised by whoever owns the stock leaving, so only the
        # source side is authorized here. The destination is checked by the
        # `receive` action, which the destination owner performs.
        assert_actor_location_access(
            self,
            branch=validated_data.get("source_branch"),
            warehouse=validated_data.get("source_warehouse"),
        )
        transfer = StockTransfer.objects.create(
            **validated_data,
            ref_number=generate_ref_number("TRF"),
            requested_by=user,
            status=StockTransfer.STATUS_PENDING,
        )
        for line_data in lines_data:
            StockTransferLine.objects.create(transfer=transfer, **line_data)
        return transfer


class StockRequestLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockRequestLine
        fields = [
            "id",
            "product",
            "variant",
            "quantity_requested",
            "quantity_approved",
        ]
        read_only_fields = ["id", "quantity_approved"]


class StockRequestSerializer(serializers.ModelSerializer):
    lines = StockRequestLineSerializer(many=True)
    requested_by_email = serializers.CharField(
        source="requested_by.email", read_only=True, default=""
    )
    approved_by_email = serializers.CharField(
        source="approved_by.email", read_only=True, default=""
    )
    fulfilled_by_email = serializers.CharField(
        source="fulfilled_by.email", read_only=True, default=""
    )
    fulfilled_transfer_ref = serializers.CharField(
        source="fulfilled_transfer.ref_number", read_only=True, default=""
    )

    class Meta:
        model = StockRequest
        fields = [
            "id",
            "request_type",
            "requesting_branch",
            "source_branch",
            "source_warehouse",
            "status",
            "priority",
            "ref_number",
            "notes",
            "requested_by",
            "requested_by_email",
            "approved_by",
            "approved_by_email",
            "fulfilled_by",
            "fulfilled_by_email",
            "fulfilled_transfer",
            "fulfilled_transfer_ref",
            "lines",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "ref_number",
            "requested_by",
            "approved_by",
            "fulfilled_by",
            "fulfilled_transfer",
            "created_at",
            "updated_at",
        ]

    def create(self, validated_data):
        from apps.inventory.utils import generate_ref_number

        lines_data = validated_data.pop("lines")
        # A request is raised by the branch that needs the stock, so the
        # requesting branch is the side to authorize. source_branch and
        # source_warehouse name who should fulfil it, so they are intentionally
        # not access-checked.
        assert_actor_location_access(
            self, branch=validated_data.get("requesting_branch")
        )
        request = StockRequest.objects.create(
            **validated_data,
            ref_number=generate_ref_number("REQ"),
            status=StockRequest.STATUS_PENDING,
            requested_by=self.context.get("request").user,
        )
        for line_data in lines_data:
            StockRequestLine.objects.create(request=request, **line_data)
        return request
