"""Views for product packages, label presets, and barcode/QR generation."""

from __future__ import annotations

import base64
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.access.permissions import HasAnyFeaturePermission, HasFeaturePermission
from apps.branch.models import Branch
from apps.inventory.label_helpers import ensure_label_permission, resolve_label_preset
from apps.inventory.models import LabelPreset, ProductPackage, ScanProfile
from apps.inventory.models.location import Warehouse
from apps.inventory.openapi import (
    INVENTORY_PUBLIC_TAG,
    INVENTORY_TENANT_TAG,
    document_crud_view,
    document_inventory_get_api_view,
    document_inventory_post_api_view,
)
from apps.inventory.serializers.packaging import (
    AssignPackageBarcodeSerializer,
    BarcodeAssignRequestSerializer,
    BarcodeGenerateRequestSerializer,
    BarcodeImageResponseSerializer,
    BarcodeRenderRequestSerializer,
    BarcodeResolveResponseSerializer,
    LabelBatchRequestSerializer,
    LabelOutputSerializer,
    LabelPresetSerializer,
    LabelPreviewRequestSerializer,
    ProductPackageSerializer,
    PublicScanResponseSerializer,
    ScanProfileSerializer,
)
from apps.inventory.services.barcode import (
    BarcodeAssignmentService,
    BarcodeImageService,
    LabelBatchService,
    ScanResolutionService,
)
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.responses.exceptions import DomainAPIException
from shared.views import ModelCRUDView


def _format_decimal(value) -> str:
    if value is None:
        return "0"
    text = str(value)
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def _build_scan_payload(match, profile: ScanProfile | None) -> dict:
    flags = LabelBatchService._scan_fields_for(profile)
    product = match.product
    payload: dict = {}
    if flags.get("product_name"):
        payload["product_name"] = match.package.name if match.package else product.name
    if flags.get("sku"):
        if match.package:
            payload["sku"] = match.package.sku
        elif match.variant:
            payload["sku"] = match.variant.sku
        else:
            payload["sku"] = product.sku
    if flags.get("barcode"):
        payload["barcode"] = match.barcode
    if flags.get("price"):
        price = match.variant.price if match.variant else product.price
        payload["price"] = str(price)
    if flags.get("unit_quantity") and match.package:
        payload["unit_quantity"] = match.package.unit_quantity
    if flags.get("package_name") and match.package:
        payload["package_name"] = match.package.name
    LabelBatchService._append_product_date_fields(
        payload,
        product=product,
        flags=flags,
    )
    return payload


def _build_public_scan_response(match, profile: ScanProfile | None) -> dict:
    return {
        "entity_type": match.entity_type,
        "details": _build_scan_payload(match, profile),
    }


def _resolve_scan_profile(profile_id: str | None) -> ScanProfile | None:
    if profile_id:
        return ScanProfile.objects.filter(pk=profile_id).first()
    return ScanProfile.objects.order_by("name").first()


def _resolve_response(
    match, branch_id: UUID | None, profile: ScanProfile | None
) -> dict:
    stock = (
        ScanResolutionService.branch_stock(branch_id=branch_id, match=match)
        if branch_id
        else 0
    )
    product = match.product
    name = match.package.name if match.package else product.name
    if match.variant and not match.package:
        name = f"{product.name} ({match.variant.sku})"
    sku = product.sku
    price = product.price
    if match.package:
        sku = match.package.sku
        price = product.price
    elif match.variant:
        sku = match.variant.sku
        price = match.variant.price

    return {
        "entity_type": match.entity_type,
        "product_id": str(product.id),
        "variant_id": str(match.variant.id) if match.variant else None,
        "package_id": str(match.package.id) if match.package else None,
        "barcode": match.barcode,
        "name": name,
        "sku": sku,
        "price": _format_decimal(price),
        "unit_quantity": match.unit_quantity,
        "available_stock": _format_decimal(stock),
        "scan_payload": _build_scan_payload(match, profile),
    }


def _generate_labels_from_request(request, data: dict) -> list[dict]:
    try:
        preset = resolve_label_preset(data)
    except ValueError as exc:
        if str(exc) == "preset_not_found":
            raise DomainAPIException(
                error_code=ErrorCode.NOT_FOUND,
                user_message="Label preset not found.",
                status_code=404,
            ) from exc
        raise

    ensure_label_permission(request.user, preset.code_type, "view")

    profile = None
    if data.get("scan_profile_id"):
        profile = ScanProfile.objects.filter(pk=data["scan_profile_id"]).first()
    branch = None
    if data.get("branch_id"):
        branch = Branch.objects.filter(pk=data["branch_id"]).first()
    warehouse = None
    if data.get("warehouse_id"):
        warehouse = Warehouse.objects.filter(pk=data["warehouse_id"]).first()

    return LabelBatchService.generate_batch(
        items=data.get("items") or [],
        preset=preset,
        profile=profile,
        branch=branch,
        warehouse=warehouse,
        tenant_host=request.get_host().split(":")[0],
        print_fields_override=data.get("print_fields"),
    )


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "list": {
            "summary": "List product packages",
            "description": (
                "Returns tenant-scoped wholesale/case packaging units with barcodes. "
                "Requires barcodes or qrcodes view permission."
            ),
        },
        "create": {
            "summary": "Create product package",
            "description": (
                "Creates a packaging unit linked to a product or variant. "
                "Requires products edit permission."
            ),
        },
        "retrieve": {
            "summary": "Get product package",
            "description": "Returns a single packaging unit by id.",
        },
        "update": {
            "summary": "Update product package",
            "description": "Partial or full update of a packaging unit.",
        },
        "destroy": {
            "summary": "Delete product package",
            "description": "Soft-deactivates or removes a packaging unit.",
        },
    },
)
class ProductPackageListCreateView(ModelCRUDView):
    queryset = ProductPackage.objects.select_related("product", "variant").order_by(
        "name"
    )
    serializer_class = ProductPackageSerializer
    permission_classes = [
        HasAnyFeaturePermission.require("barcodes", "qrcodes", level="view")
    ]

    def get_queryset(self):
        qs = super().get_queryset()
        product_id = self.request.query_params.get("product", "").strip()
        if product_id:
            qs = qs.filter(product_id=product_id)
        return qs

    def get_permissions(self):
        if self.request.method in ("POST", "PUT", "PATCH", "DELETE"):
            return [HasFeaturePermission.require("products", "edit")()]
        return super().get_permissions()


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "retrieve": {
            "summary": "Get product package",
            "description": "Returns a single packaging unit by id.",
        },
        "update": {
            "summary": "Update product package",
            "description": "Partial or full update of a packaging unit.",
        },
        "destroy": {
            "summary": "Delete product package",
            "description": "Removes a packaging unit.",
        },
    },
)
class ProductPackageDetailView(ProductPackageListCreateView):
    permission_classes = [
        HasAnyFeaturePermission.require("barcodes", "qrcodes", level="view")
    ]

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH", "DELETE"):
            return [HasFeaturePermission.require("products", "edit")()]
        return super().get_permissions()


@document_inventory_post_api_view(
    tags=[INVENTORY_TENANT_TAG],
    summary="Assign package barcode",
    description=(
        "Generates or assigns a unique barcode to a product package. "
        "Requires products edit permission."
    ),
    request_serializer=AssignPackageBarcodeSerializer,
    response_serializer=ProductPackageSerializer,
)
class ProductPackageAssignBarcodeView(APIView):
    permission_classes = [HasFeaturePermission.require("products", "edit")]

    def post(self, request, pk):
        package = ProductPackage.objects.filter(pk=pk).first()
        if package is None:
            return error_response(
                message="Package not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        serializer = AssignPackageBarcodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        barcode = BarcodeAssignmentService.assign_unique(
            entity_type="package",
            entity_id=package.id,
            barcode=serializer.validated_data.get("barcode"),
        )
        package.refresh_from_db()
        return success_response(
            data={**ProductPackageSerializer(package).data, "barcode": barcode},
            message="Package barcode assigned.",
        )


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "list": {
            "summary": "List label presets",
            "description": "Returns predefined and custom label size presets.",
        },
        "create": {
            "summary": "Create label preset",
            "description": "Creates a tenant custom label preset.",
        },
        "retrieve": {
            "summary": "Get label preset",
            "description": "Returns one preset.",
        },
        "update": {
            "summary": "Update label preset",
            "description": "Updates a custom preset.",
        },
        "destroy": {
            "summary": "Delete label preset",
            "description": "Deletes a custom preset.",
        },
    },
)
class LabelPresetListCreateView(ModelCRUDView):
    queryset = LabelPreset.objects.order_by("name")
    serializer_class = LabelPresetSerializer
    permission_classes = [
        HasAnyFeaturePermission.require("barcodes", "qrcodes", level="view")
    ]

    def get_queryset(self):
        qs = super().get_queryset()
        code_type = self.request.query_params.get("code_type", "").strip()
        if code_type:
            qs = qs.filter(code_type=code_type)
        return qs

    def get_permissions(self):
        if self.request.method in ("POST", "PUT", "PATCH", "DELETE"):
            return [
                HasAnyFeaturePermission.require("barcodes", "qrcodes", level="edit")()
            ]
        return super().get_permissions()

    def _destroy(self, pk):
        instance = self.get_object()
        if instance.is_system:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="System label presets cannot be deleted.",
                status_code=400,
            )
        return super()._destroy(pk)


class LabelPresetDetailView(LabelPresetListCreateView):
    def _destroy(self, pk):
        instance = self.get_object()
        if instance.is_system:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="System label presets cannot be deleted.",
                status_code=400,
            )
        return super()._destroy(pk)


@document_crud_view(
    tags=[INVENTORY_TENANT_TAG],
    operations={
        "list": {
            "summary": "List scan profiles",
            "description": "Returns scan/print field profiles for labels.",
        },
        "create": {
            "summary": "Create scan profile",
            "description": "Creates a scan profile.",
        },
        "retrieve": {
            "summary": "Get scan profile",
            "description": "Returns one profile.",
        },
        "update": {
            "summary": "Update scan profile",
            "description": "Updates a profile.",
        },
        "destroy": {
            "summary": "Delete scan profile",
            "description": "Deletes a profile.",
        },
    },
)
class ScanProfileListCreateView(ModelCRUDView):
    queryset = ScanProfile.objects.order_by("name")
    serializer_class = ScanProfileSerializer
    permission_classes = [
        HasAnyFeaturePermission.require("barcodes", "qrcodes", level="view")
    ]

    def get_permissions(self):
        if self.request.method in ("POST", "PUT", "PATCH", "DELETE"):
            return [
                HasAnyFeaturePermission.require("barcodes", "qrcodes", level="edit")()
            ]
        return super().get_permissions()


class ScanProfileDetailView(ScanProfileListCreateView):
    pass


@document_inventory_post_api_view(
    tags=[INVENTORY_TENANT_TAG],
    summary="Preview single label",
    description=(
        "Generates a single barcode or QR label preview as base64 PNG. "
        "Accepts preset_id or label_size with code_type. "
        "Requires barcodes or qrcodes view permission matching code type."
    ),
    request_serializer=LabelPreviewRequestSerializer,
    response_serializer=LabelOutputSerializer,
)
class LabelPreviewView(APIView):
    permission_classes = [
        HasAnyFeaturePermission.require("barcodes", "qrcodes", level="view")
    ]

    def post(self, request):
        serializer = LabelPreviewRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            labels = _generate_labels_from_request(
                request,
                {
                    **data,
                    "items": [
                        {
                            "entity_type": data["entity_type"],
                            "entity_id": data["entity_id"],
                            "quantity": 1,
                        }
                    ],
                },
            )
        except DomainAPIException as exc:
            return error_response(
                message=exc.user_message,
                error_code=str(exc.error_code),
                http_status=exc.status_code,
            )
        return success_response(data=labels[0], message="Label preview generated.")


@document_inventory_post_api_view(
    tags=[INVENTORY_TENANT_TAG],
    summary="Generate label batch",
    description=(
        "Generates multiple barcode or QR labels for products, variants, or packages. "
        "Accepts preset_id or label_size with code_type. Optional warehouse_id, "
        "branch_id, and print_fields override."
    ),
    request_serializer=LabelBatchRequestSerializer,
    response_serializer=LabelOutputSerializer,
)
class LabelBatchView(APIView):
    permission_classes = [
        HasAnyFeaturePermission.require("barcodes", "qrcodes", level="view")
    ]

    def post(self, request):
        serializer = LabelBatchRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            labels = _generate_labels_from_request(request, serializer.validated_data)
        except DomainAPIException as exc:
            return error_response(
                message=exc.user_message,
                error_code=str(exc.error_code),
                http_status=exc.status_code,
            )
        return success_response(data=labels, message="Labels generated.")


def _barcode_image_payload(*, code: str, symbology: str) -> dict[str, str]:
    effective = BarcodeImageService.resolve_symbology(code=code, symbology=symbology)
    png = BarcodeImageService.render_png(code=code, symbology=effective)
    return {
        "barcode": code,
        "symbology": effective,
        "image_base64": base64.b64encode(png).decode("ascii"),
    }


@document_inventory_post_api_view(
    tags=[INVENTORY_TENANT_TAG],
    summary="Generate product barcode with image",
    description=(
        "Generates a unique candidate barcode value and PNG image preview without "
        "persisting to a product. Used by add/edit product forms before save. "
        "Requires products edit permission."
    ),
    request_serializer=BarcodeGenerateRequestSerializer,
    response_serializer=BarcodeImageResponseSerializer,
)
class BarcodeGenerateView(APIView):
    permission_classes = [HasFeaturePermission.require("products", "edit")]

    def post(self, request):
        serializer = BarcodeGenerateRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        prefix = (serializer.validated_data.get("prefix") or "PRD").strip() or "PRD"
        symbology = serializer.validated_data.get("symbology", "code128")
        code = BarcodeAssignmentService.generate_code(prefix=prefix[:3].upper())
        return success_response(
            data=_barcode_image_payload(code=code, symbology=symbology),
            message="Barcode generated.",
        )


@document_inventory_post_api_view(
    tags=[INVENTORY_TENANT_TAG],
    summary="Render barcode image from code",
    description=(
        "Renders a PNG barcode image for a given code and symbology. Optionally "
        "validates uniqueness excluding an existing product or variant when editing. "
        "Requires products view permission."
    ),
    request_serializer=BarcodeRenderRequestSerializer,
    response_serializer=BarcodeImageResponseSerializer,
)
class BarcodeRenderView(APIView):
    permission_classes = [HasFeaturePermission.require("products", "view")]

    def post(self, request):
        serializer = BarcodeRenderRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        code = serializer.validated_data["code"].strip()
        if not code:
            return error_response(
                message="Barcode code is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        symbology = serializer.validated_data.get("symbology", "code128")
        exclude: dict[str, UUID | None] = {}
        if serializer.validated_data.get("exclude_product_id"):
            exclude["product"] = serializer.validated_data["exclude_product_id"]
        if serializer.validated_data.get("exclude_variant_id"):
            exclude["variant"] = serializer.validated_data["exclude_variant_id"]
        try:
            BarcodeAssignmentService.validate_unique(code, exclude=exclude or None)
        except DomainAPIException as exc:
            return error_response(
                message=exc.user_message,
                error_code=str(exc.error_code),
                http_status=exc.status_code,
            )
        return success_response(
            data=_barcode_image_payload(code=code, symbology=symbology),
            message="Barcode rendered.",
        )


@document_inventory_post_api_view(
    tags=[INVENTORY_TENANT_TAG],
    summary="Bulk assign product barcodes",
    description="Auto-assigns unique barcodes to products missing codes.",
    request_serializer=BarcodeAssignRequestSerializer,
    response_serializer=BarcodeResolveResponseSerializer,
    many=True,
)
class BarcodeBulkAssignView(APIView):
    permission_classes = [HasFeaturePermission.require("barcodes", "edit")]

    def post(self, request):
        serializer = BarcodeAssignRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        results = BarcodeAssignmentService.bulk_assign_products(
            serializer.validated_data.get("product_ids", [])
        )
        return success_response(data=results, message="Barcodes assigned.")


@document_inventory_get_api_view(
    tags=[INVENTORY_TENANT_TAG],
    summary="Resolve barcode scan",
    description=(
        "Authenticated inventory scan lookup resolving product, variant, or package "
        "by barcode code. Scan payload may include manufactured_at and expires_at "
        "when enabled on the tenant scan profile."
    ),
    response_serializer=BarcodeResolveResponseSerializer,
    include_not_found=True,
)
class BarcodeResolveView(APIView):
    permission_classes = [
        HasAnyFeaturePermission.require("barcodes", "qrcodes", level="view")
    ]

    def get(self, request):
        code = request.query_params.get("code", "").strip()
        branch_id = request.query_params.get("branch", "").strip() or None
        profile_id = request.query_params.get("scan_profile_id", "").strip() or None
        profile = _resolve_scan_profile(profile_id)
        try:
            match = ScanResolutionService.resolve(code)
        except DomainAPIException as exc:
            return error_response(
                message=exc.user_message,
                error_code=str(exc.error_code),
                http_status=exc.status_code,
            )
        branch_uuid = UUID(branch_id) if branch_id else None
        data = _resolve_response(match, branch_uuid, profile)
        return success_response(data=data, message="Scan resolved.")


@extend_schema(auth=[])
@document_inventory_get_api_view(
    tags=[INVENTORY_PUBLIC_TAG],
    summary="Public product scan lookup",
    description=(
        "Unauthenticated tenant-scoped lookup for consumer QR code scans. "
        "Resolves a barcode against package, variant, then product and returns "
        "only fields enabled on the tenant scan profile (product name, SKU, price, "
        "package name, unit quantity, barcode, manufactured_at, expires_at). Does not "
        "expose stock levels or internal identifiers."
    ),
    response_serializer=PublicScanResponseSerializer,
    include_not_found=True,
)
class PublicScanView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, code: str):
        normalized = (code or "").strip()
        profile_id = request.query_params.get("scan_profile_id", "").strip() or None
        profile = _resolve_scan_profile(profile_id)
        try:
            match = ScanResolutionService.resolve(normalized)
        except DomainAPIException as exc:
            return error_response(
                message=exc.user_message,
                error_code=str(exc.error_code),
                http_status=exc.status_code,
            )
        data = _build_public_scan_response(match, profile)
        return success_response(data=data, message="Public scan resolved.")
