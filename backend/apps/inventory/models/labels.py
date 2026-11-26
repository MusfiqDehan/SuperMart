from django.db import models

from shared.models import BaseModel


class LabelPreset(BaseModel):
    CODE_BARCODE = "barcode"
    CODE_QRCODE = "qrcode"
    CODE_TYPE_CHOICES = [
        (CODE_BARCODE, "Barcode"),
        (CODE_QRCODE, "QR Code"),
    ]

    SYMB_CODE128 = "code128"
    SYMB_EAN13 = "ean13"
    SYMB_UPCA = "upca"
    SYMBOLOGY_CHOICES = [
        (SYMB_CODE128, "Code 128"),
        (SYMB_EAN13, "EAN-13"),
        (SYMB_UPCA, "UPC-A"),
    ]

    name = models.CharField(max_length=100)
    code_type = models.CharField(max_length=20, choices=CODE_TYPE_CHOICES)
    width_mm = models.DecimalField(max_digits=8, decimal_places=2)
    height_mm = models.DecimalField(max_digits=8, decimal_places=2)
    symbology = models.CharField(
        max_length=20,
        choices=SYMBOLOGY_CHOICES,
        default=SYMB_CODE128,
        blank=True,
    )
    is_system = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class ScanProfile(BaseModel):
    QR_MODE_URL = "url"
    QR_MODE_CODE = "code"
    QR_PAYLOAD_MODE_CHOICES = [
        (QR_MODE_URL, "URL"),
        (QR_MODE_CODE, "Code"),
    ]

    name = models.CharField(max_length=100)
    print_fields = models.JSONField(default=dict, blank=True)
    scan_fields = models.JSONField(default=dict, blank=True)
    qr_payload_mode = models.CharField(
        max_length=10,
        choices=QR_PAYLOAD_MODE_CHOICES,
        default=QR_MODE_CODE,
    )
    public_base_url = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
