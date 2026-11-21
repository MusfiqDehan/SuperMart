"""Configuration app constants (no model/service imports)."""

OUTPUT_THERMAL = "thermal"
OUTPUT_A4 = "a4"
OUTPUT_EMAIL = "email"
OUTPUT_DIGITAL = "digital"

FORMATTER_JSON = "json"
FORMATTER_ESC_POS = "escpos"
FORMATTER_PDF = "pdf"
FORMATTER_HTML = "html"

PAPER_THERMAL_58MM = "thermal_58mm"
PAPER_THERMAL_80MM = "thermal_80mm"
PAPER_A4 = "a4"

OUTPUT_CHANNEL_CHOICES = [
    (OUTPUT_THERMAL, "Thermal Printer"),
    (OUTPUT_A4, "A4 Printer"),
    (OUTPUT_EMAIL, "Email Receipt"),
    (OUTPUT_DIGITAL, "Digital Receipt"),
]

FORMATTER_CHOICES = [
    (FORMATTER_JSON, "JSON"),
    (FORMATTER_ESC_POS, "ESC/POS"),
    (FORMATTER_PDF, "PDF"),
    (FORMATTER_HTML, "HTML"),
]

PAPER_PROFILE_CHOICES = [
    (PAPER_THERMAL_58MM, "58mm Thermal"),
    (PAPER_THERMAL_80MM, "80mm Thermal"),
    (PAPER_A4, "A4"),
]

RECEIPT_OUTPUT_CATALOG = [
    {
        "key": OUTPUT_THERMAL,
        "label": "Thermal Printer",
        "default_formatter": FORMATTER_ESC_POS,
        "default": True,
    },
    {
        "key": OUTPUT_A4,
        "label": "A4 Printer",
        "default_formatter": FORMATTER_PDF,
        "default": True,
    },
    {
        "key": OUTPUT_EMAIL,
        "label": "Email Receipt",
        "default_formatter": FORMATTER_HTML,
        "default": False,
    },
    {
        "key": OUTPUT_DIGITAL,
        "label": "Digital Receipt",
        "default_formatter": FORMATTER_JSON,
        "default": True,
    },
]

DEFAULT_ENABLED_OUTPUTS: dict[str, bool] = {
    str(item["key"]): bool(item["default"]) for item in RECEIPT_OUTPUT_CATALOG
}

OUTPUT_TO_DEFAULT_FORMATTER: dict[str, str] = {
    str(item["key"]): str(item["default_formatter"]) for item in RECEIPT_OUTPUT_CATALOG
}
