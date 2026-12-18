from __future__ import annotations

from django.http import HttpResponse
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.views import APIView

from apps.access.permissions import HasFeaturePermission
from apps.branch.models import Branch
from apps.configuration.models import (
    POSCheckoutReceiptBranchConfig,
    POSReceiptPrinterDevice,
)
from apps.configuration.openapi import CONFIGURATION_TENANT_TAG, envelope_responses
from apps.configuration.openapi_schemas import (
    POSCheckoutReceiptPatchSerializer,
    POSCheckoutReceiptPayloadSerializer,
)
from apps.configuration.serializers.pos_receipt import POSReceiptPrinterDeviceSerializer
from apps.configuration.services.pos_receipt import ReceiptService
from apps.configuration.services.printer import PrinterService
from apps.configuration.services.printer.constants import (
    FORMATTER_ESC_POS,
    FORMATTER_HTML,
    FORMATTER_JSON,
    FORMATTER_PDF,
    OUTPUT_A4,
    OUTPUT_DIGITAL,
    OUTPUT_EMAIL,
    OUTPUT_THERMAL,
)
from apps.configuration.services.printer.types import RenderedReceipt
from apps.inventory.models import Sale
from apps.inventory.views.pos import _branch_access_response
from shared.openapi import document_crud_view
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.responses.exceptions import DomainAPIException
from shared.tenancy.helpers import assert_user_branch_access, is_tenant_admin_user
from shared.views import ModelCRUDView

_CONFIG_TEXT_FIELDS = (
    "return_policy_text",
    "header_text",
    "footer_text",
)
_CONFIG_OUTPUT_FIELDS = (
    "default_output_channel",
    "default_formatter",
    "paper_profile",
    "printer_settings",
)


@extend_schema_view(
    get=extend_schema(
        tags=[CONFIGURATION_TENANT_TAG],
        summary="Get checkout receipt field configuration",
        description=(
            "Returns the receipt field catalog (`available_fields`), output channel "
            "catalog (`available_outputs`), effective toggles, printer devices, and "
            "defaults. Without ?branch= returns tenant-wide defaults. With ?branch= "
            "merges branch overrides. Requires pos view."
        ),
        responses=envelope_responses(
            (status.HTTP_200_OK, "Receipt configuration envelope."),
            (status.HTTP_403_FORBIDDEN, "Branch access denied."),
        ),
    ),
    patch=extend_schema(
        tags=[CONFIGURATION_TENANT_TAG],
        summary="Update checkout receipt field configuration",
        description=(
            "PATCH without ?branch= updates the tenant-wide receipt config singleton "
            "(tenant admins only). PATCH with ?branch=<own> creates or updates that "
            "branch's override. Accepts field/output toggles, printer defaults, and "
            "policy/header/footer text. Requires pos edit permission."
        ),
        request=POSCheckoutReceiptPatchSerializer,
        responses=envelope_responses(
            (status.HTTP_200_OK, "Updated receipt configuration envelope."),
            (status.HTTP_403_FORBIDDEN, "Permission denied."),
        ),
    ),
)
class POSCheckoutReceiptConfigView(APIView):
    permission_classes = [HasFeaturePermission.require("pos", "view")]

    def get_permissions(self):
        if self.request.method == "PATCH":
            return [HasFeaturePermission.require("pos", "edit")()]
        return super().get_permissions()

    def get(self, request):
        branch_id = request.query_params.get("branch", "").strip()
        if branch_id:
            denied = _branch_access_response(request.user, branch_id)
            if denied is not None:
                return denied
        base = ReceiptService.get_or_create_base_config()
        override = None
        if branch_id:
            override = POSCheckoutReceiptBranchConfig.objects.filter(
                branch_id=branch_id
            ).first()
        return success_response(
            data=ReceiptService.effective_config_dict(
                base, override, branch_id=branch_id or None
            ),
            message="Receipt configuration retrieved.",
        )

    def patch(self, request):
        branch_id = request.query_params.get("branch", "").strip()
        if branch_id:
            denied = _branch_access_response(request.user, branch_id)
            if denied is not None:
                return denied
        else:
            if not is_tenant_admin_user(request.user):
                return error_response(
                    message="Only tenant admins may update the base receipt configuration.",
                    error_code=str(ErrorCode.PERMISSION_DENIED),
                    http_status=status.HTTP_403_FORBIDDEN,
                )

        serializer = POSCheckoutReceiptPatchSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data
        base = ReceiptService.get_or_create_base_config()

        if branch_id:
            override, _ = POSCheckoutReceiptBranchConfig.objects.get_or_create(
                branch_id=branch_id
            )
            if "enabled_fields" in validated:
                current = override.enabled_fields or {}
                current.update(validated["enabled_fields"])
                override.enabled_fields = current
            if "enabled_outputs" in validated:
                current = override.enabled_outputs or {}
                current.update(validated["enabled_outputs"])
                override.enabled_outputs = current
            for field in _CONFIG_TEXT_FIELDS + _CONFIG_OUTPUT_FIELDS:
                if field in validated:
                    setattr(override, field, validated[field])
            override.save()
            override.refresh_from_db()
            return success_response(
                data=ReceiptService.effective_config_dict(
                    base, override, branch_id=branch_id
                ),
                message="Receipt branch configuration updated.",
            )

        if "enabled_fields" in validated:
            current = base.enabled_fields or ReceiptService.default_enabled_fields()
            current.update(validated["enabled_fields"])
            base.enabled_fields = current
        if "enabled_outputs" in validated:
            current = base.enabled_outputs or ReceiptService.default_enabled_outputs()
            current.update(validated["enabled_outputs"])
            base.enabled_outputs = current
        for field in _CONFIG_TEXT_FIELDS + _CONFIG_OUTPUT_FIELDS:
            if field in validated:
                setattr(base, field, validated[field])
        base.save()
        base.refresh_from_db()
        return success_response(
            data=ReceiptService.effective_config_dict(base, None),
            message="Receipt configuration updated.",
        )


def _get_sale_for_receipt(request, sale_id):
    sale = Sale.objects.select_related("branch").filter(pk=sale_id).first()
    if sale is None:
        return None, error_response(
            message="Sale not found.",
            error_code=str(ErrorCode.NOT_FOUND),
            http_status=status.HTTP_404_NOT_FOUND,
        )
    try:
        assert_user_branch_access(request.user, sale.branch_id)
    except DomainAPIException as exc:
        return None, error_response(
            message=exc.user_message,
            error_code=exc.error_code,
            http_status=exc.status_code,
        )
    return sale, None


def _http_response_from_rendered(rendered: RenderedReceipt) -> HttpResponse:
    response = HttpResponse(rendered.body, content_type=rendered.content_type)
    if rendered.filename:
        disposition = "inline" if rendered.is_text else "attachment"
        response["Content-Disposition"] = (
            f'{disposition}; filename="{rendered.filename}"'
        )
    return response


def _render_sale_receipt(
    sale: Sale,
    *,
    output_channel: str | None = None,
    formatter: str | None = None,
    device_id: str | None = None,
    validate_output: bool = True,
) -> RenderedReceipt:
    config = ReceiptService.get_effective_config(sale.branch)
    receipt = ReceiptService.build_receipt_data(sale, config=config)
    profile = None
    if device_id:
        device = POSReceiptPrinterDevice.objects.filter(
            pk=device_id, branch=sale.branch, is_active=True
        ).first()
        if device is None:
            raise DomainAPIException(
                error_code=ErrorCode.NOT_FOUND,
                user_message="Printer device not found for this branch.",
                status_code=404,
            )
        profile = PrinterService.profile_from_device(device)
    return PrinterService.render(
        receipt,
        output_channel=output_channel,
        formatter=formatter,
        profile=profile,
        enabled_outputs=config.get("enabled_outputs"),
        validate_output=validate_output,
    )


@extend_schema(
    tags=[CONFIGURATION_TENANT_TAG],
    summary="Reprint checkout receipt",
    description=(
        "Returns a printable receipt for a completed sale. Default is digital JSON. "
        "Use ?output=thermal|a4|email|digital and ?formatter=escpos|pdf|html|json, "
        "or optional ?device=<printer_device_id> for branch-registered devices."
    ),
    responses={
        status.HTTP_200_OK: OpenApiResponse(
            response=POSCheckoutReceiptPayloadSerializer,
            description="Receipt payload or binary depending on formatter.",
        ),
        status.HTTP_403_FORBIDDEN: OpenApiResponse(description="Branch access denied."),
        status.HTTP_404_NOT_FOUND: OpenApiResponse(description="Sale not found."),
    },
)
class POSCheckoutReceiptRenderView(APIView):
    permission_classes = [HasFeaturePermission.require("pos", "view")]

    def get(self, request, sale_id):
        sale, error = _get_sale_for_receipt(request, sale_id)
        if error is not None:
            return error
        output = request.query_params.get("output", OUTPUT_DIGITAL).strip()
        formatter = request.query_params.get("formatter", FORMATTER_JSON).strip()
        device_id = request.query_params.get("device", "").strip() or None
        try:
            rendered = _render_sale_receipt(
                sale,
                output_channel=output,
                formatter=formatter,
                device_id=device_id,
            )
        except DomainAPIException as exc:
            return error_response(
                message=exc.user_message,
                error_code=exc.error_code,
                http_status=exc.status_code,
            )
        if rendered.content_type == "application/json":
            import json

            return success_response(
                data=json.loads(rendered.body.decode("utf-8")),
                message="Receipt retrieved.",
            )
        return _http_response_from_rendered(rendered)


class _FormattedReceiptView(APIView):
    permission_classes = [HasFeaturePermission.require("pos", "view")]
    output_channel: str = OUTPUT_DIGITAL
    formatter: str = FORMATTER_JSON

    def get(self, request, sale_id):
        sale, error = _get_sale_for_receipt(request, sale_id)
        if error is not None:
            return error
        device_id = request.query_params.get("device", "").strip() or None
        try:
            rendered = _render_sale_receipt(
                sale,
                output_channel=self.output_channel,
                formatter=self.formatter,
                device_id=device_id,
                validate_output=False,
            )
        except DomainAPIException as exc:
            return error_response(
                message=exc.user_message,
                error_code=exc.error_code,
                http_status=exc.status_code,
            )
        return _http_response_from_rendered(rendered)


@extend_schema(
    tags=[CONFIGURATION_TENANT_TAG],
    summary="Download checkout receipt PDF",
    description="Returns an A4 PDF receipt for a completed sale.",
    responses={status.HTTP_200_OK: OpenApiResponse(description="application/pdf")},
)
class POSCheckoutReceiptPdfView(_FormattedReceiptView):
    output_channel = OUTPUT_A4
    formatter = FORMATTER_PDF


@extend_schema(
    tags=[CONFIGURATION_TENANT_TAG],
    summary="Download checkout receipt HTML",
    description="Returns HTML receipt content suitable for email or browser preview.",
    responses={status.HTTP_200_OK: OpenApiResponse(description="text/html")},
)
class POSCheckoutReceiptHtmlView(_FormattedReceiptView):
    output_channel = OUTPUT_EMAIL
    formatter = FORMATTER_HTML


@extend_schema(
    tags=[CONFIGURATION_TENANT_TAG],
    summary="Download checkout receipt ESC/POS",
    description="Returns raw ESC/POS bytes for thermal printers.",
    responses={
        status.HTTP_200_OK: OpenApiResponse(description="application/octet-stream")
    },
)
class POSCheckoutReceiptEscPosView(_FormattedReceiptView):
    output_channel = OUTPUT_THERMAL
    formatter = FORMATTER_ESC_POS


@document_crud_view(
    tags=[CONFIGURATION_TENANT_TAG],
    operations={
        "GET": {
            "summary": "List receipt printer devices",
            "description": (
                "Lists branch-registered receipt printer/output devices. "
                "Requires ?branch= and pos view permission."
            ),
        },
        "POST": {
            "summary": "Register receipt printer device",
            "description": (
                "Registers a printer/output device for a branch. Branch managers may "
                "only register devices for their own branch. Requires pos edit."
            ),
            "request": POSReceiptPrinterDeviceSerializer,
        },
    },
)
class POSReceiptPrinterDeviceListCreateView(ModelCRUDView):
    permission_classes = [HasFeaturePermission.require("pos", "view")]
    queryset = POSReceiptPrinterDevice.objects.select_related("branch").order_by("name")
    serializer_class = POSReceiptPrinterDeviceSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [HasFeaturePermission.require("pos", "edit")()]
        return super().get_permissions()

    def get_queryset(self):
        from shared.tenancy.helpers import scope_queryset_by_branch_access

        qs = super().get_queryset()
        branch_id = self.request.query_params.get("branch", "").strip() or None
        return scope_queryset_by_branch_access(
            qs,
            self.request.user,
            branch_field="branch_id",
            branch_filter_id=branch_id,
        )

    def _list(self, request):
        branch_id = request.query_params.get("branch", "").strip()
        if not branch_id:
            return error_response(
                message="Query parameter branch is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        denied = _branch_access_response(request.user, branch_id)
        if denied is not None:
            return denied
        return super()._list(request)

    def _create(self, request):
        branch_id = request.data.get("branch") or request.query_params.get("branch")
        if not branch_id:
            return error_response(
                message="branch is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        denied = _branch_access_response(request.user, branch_id)
        if denied is not None:
            return denied
        branch = Branch.objects.filter(pk=branch_id).first()
        if branch is None:
            return error_response(
                message="Branch not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        return super()._create(request)


@document_crud_view(
    tags=[CONFIGURATION_TENANT_TAG],
    operations={
        "GET": {
            "summary": "Get receipt printer device",
            "description": "Returns a single branch printer device by id.",
        },
        "PATCH": {
            "summary": "Update receipt printer device",
            "description": "Partially updates a branch printer device.",
            "request": POSReceiptPrinterDeviceSerializer,
        },
        "DELETE": {
            "summary": "Delete receipt printer device",
            "description": "Deletes a branch printer device registration.",
        },
    },
)
class POSReceiptPrinterDeviceDetailView(POSReceiptPrinterDeviceListCreateView):
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH", "DELETE"):
            return [HasFeaturePermission.require("pos", "edit")()]
        return super().get_permissions()

    def get(self, request, pk, **kwargs):
        device = self.get_queryset().filter(pk=pk).first()
        if device is None:
            return error_response(
                message="Printer device not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        denied = _branch_access_response(request.user, device.branch_id)
        if denied is not None:
            return denied
        return success_response(
            data=self.get_serializer(device).data,
            message="Printer device retrieved.",
        )

    def patch(self, request, pk, **kwargs):
        device = self.get_queryset().filter(pk=pk).first()
        if device is None:
            return error_response(
                message="Printer device not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        denied = _branch_access_response(request.user, device.branch_id)
        if denied is not None:
            return denied
        incoming_branch = request.data.get("branch")
        if incoming_branch is not None and str(incoming_branch) != str(device.branch_id):
            denied_target = _branch_access_response(request.user, incoming_branch)
            if denied_target is not None:
                return denied_target
        return super().patch(request, pk, **kwargs)

    def delete(self, request, pk, **kwargs):
        device = self.get_queryset().filter(pk=pk).first()
        if device is None:
            return error_response(
                message="Printer device not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        denied = _branch_access_response(request.user, device.branch_id)
        if denied is not None:
            return denied
        return super().delete(request, pk, **kwargs)
