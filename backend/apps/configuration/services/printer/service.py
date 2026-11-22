"""Printer service — routes ReceiptData through formatters."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from apps.configuration.services.printer.constants import (
    DEFAULT_ENABLED_OUTPUTS,
    FORMATTER_ESC_POS,
    FORMATTER_HTML,
    FORMATTER_JSON,
    FORMATTER_PDF,
    OUTPUT_A4,
    OUTPUT_DIGITAL,
    OUTPUT_TO_DEFAULT_FORMATTER,
    PAPER_A4,
    PAPER_THERMAL_80MM,
)
from apps.configuration.services.printer.escpos_formatter import EscPosFormatter
from apps.configuration.services.printer.html_formatter import HtmlFormatter
from apps.configuration.services.printer.json_formatter import JsonFormatter
from apps.configuration.services.printer.pdf_formatter import PdfFormatter
from apps.configuration.services.printer.types import PrinterProfile, RenderedReceipt
from apps.configuration.services.receipt_dto import ReceiptData
from shared.responses.error_codes import ErrorCode
from shared.responses.exceptions import DomainAPIException

if TYPE_CHECKING:
    from apps.configuration.models import POSReceiptPrinterDevice


class ReceiptFormatter(Protocol):
    key: str
    output_channel: str

    def render(
        self, receipt: ReceiptData, profile: PrinterProfile
    ) -> RenderedReceipt: ...


_FORMATTERS: dict[str, ReceiptFormatter] = {
    FORMATTER_JSON: JsonFormatter(),
    FORMATTER_ESC_POS: EscPosFormatter(),
    FORMATTER_PDF: PdfFormatter(),
    FORMATTER_HTML: HtmlFormatter(),
}


class PrinterService:
    @classmethod
    def default_profile(
        cls,
        *,
        output_channel: str = OUTPUT_DIGITAL,
        formatter: str | None = None,
        paper_profile: str = PAPER_THERMAL_80MM,
        settings: dict | None = None,
    ) -> PrinterProfile:
        resolved_formatter = formatter or OUTPUT_TO_DEFAULT_FORMATTER.get(
            output_channel, FORMATTER_JSON
        )
        if output_channel == OUTPUT_A4:
            paper_profile = PAPER_A4
        return PrinterProfile(
            output_channel=output_channel,
            formatter=resolved_formatter,
            paper_profile=paper_profile,
            settings=settings or {},
        )

    @classmethod
    def profile_from_device(cls, device: POSReceiptPrinterDevice) -> PrinterProfile:
        return PrinterProfile(
            output_channel=device.output_channel,
            formatter=device.formatter,
            paper_profile=device.paper_profile,
            settings=device.settings or {},
        )

    @classmethod
    def validate_output_enabled(
        cls, output_channel: str, enabled_outputs: dict[str, bool] | None
    ) -> None:
        enabled = enabled_outputs or DEFAULT_ENABLED_OUTPUTS
        if not enabled.get(output_channel, False):
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message=f"Output channel '{output_channel}' is disabled for this branch.",
                status_code=400,
            )

    @classmethod
    def render(
        cls,
        receipt: ReceiptData,
        *,
        output_channel: str | None = None,
        formatter: str | None = None,
        profile: PrinterProfile | None = None,
        enabled_outputs: dict[str, bool] | None = None,
        validate_output: bool = True,
    ) -> RenderedReceipt:
        if profile is None:
            channel = output_channel or OUTPUT_DIGITAL
            profile = cls.default_profile(
                output_channel=channel,
                formatter=formatter,
            )
        if validate_output:
            cls.validate_output_enabled(profile.output_channel, enabled_outputs)
        formatter_impl = _FORMATTERS.get(profile.formatter)
        if formatter_impl is None:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message=f"Unsupported formatter '{profile.formatter}'.",
                status_code=400,
            )
        return formatter_impl.render(receipt, profile)

    @classmethod
    def render_preview(
        cls,
        receipt: ReceiptData,
        *,
        default_output_channel: str,
        default_formatter: str,
        paper_profile: str,
        printer_settings: dict | None,
        enabled_outputs: dict[str, bool] | None,
    ) -> dict:
        profile = PrinterProfile(
            output_channel=default_output_channel,
            formatter=default_formatter,
            paper_profile=paper_profile,
            settings=printer_settings or {},
        )
        rendered = cls.render(
            receipt,
            profile=profile,
            enabled_outputs=enabled_outputs,
        )
        return {
            "output_channel": rendered.output_channel,
            "formatter": rendered.formatter,
            "content_type": rendered.content_type,
            "filename": rendered.filename,
            "body_base64": (
                None
                if rendered.is_text
                else __import__("base64").b64encode(rendered.body).decode("ascii")
            ),
            "body": rendered.body.decode("utf-8") if rendered.is_text else None,
        }
