# Generated manually for barcode/qrcode packaging feature

import django.db.models.deletion
import shared.models.base
from django.db import migrations, models


def seed_label_presets(apps, schema_editor):
    LabelPreset = apps.get_model("inventory", "LabelPreset")
    presets = [
        ("A3 Barcode", "barcode", 297, 420, "code128"),
        ("A4 Barcode", "barcode", 210, 297, "code128"),
        ("A5 Barcode", "barcode", 148, 210, "code128"),
        ("A6 Barcode", "barcode", 105, 148, "code128"),
        ("A3 QR Code", "qrcode", 297, 420, "code128"),
        ("A4 QR Code", "qrcode", 210, 297, "code128"),
        ("A5 QR Code", "qrcode", 148, 210, "code128"),
        ("A6 QR Code", "qrcode", 105, 148, "code128"),
    ]
    for name, code_type, width, height, symbology in presets:
        LabelPreset.objects.get_or_create(
            name=name,
            defaults={
                "code_type": code_type,
                "width_mm": width,
                "height_mm": height,
                "symbology": symbology,
                "is_system": True,
                "is_active": True,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("inventory", "0005_pos_payment_method_posconfig"),
    ]

    operations = [
        migrations.AddField(
            model_name="product",
            name="barcode_symbology",
            field=models.CharField(
                choices=[
                    ("code128", "Code 128"),
                    ("ean13", "EAN-13"),
                    ("upca", "UPC-A"),
                ],
                default="code128",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="productvariant",
            name="barcode_symbology",
            field=models.CharField(
                choices=[
                    ("code128", "Code 128"),
                    ("ean13", "EAN-13"),
                    ("upca", "UPC-A"),
                ],
                default="code128",
                max_length=20,
            ),
        ),
        migrations.CreateModel(
            name="ProductPackage",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=shared.models.base.generate_uuid7,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "is_active",
                    models.BooleanField(
                        default=True,
                        help_text="Whether this item is active and usable",
                    ),
                ),
                (
                    "is_published",
                    models.BooleanField(
                        default=True,
                        help_text="Whether this item is published and visible",
                    ),
                ),
                ("name", models.CharField(max_length=255)),
                ("sku", models.CharField(max_length=100, unique=True)),
                ("barcode", models.CharField(blank=True, default="", max_length=100)),
                ("unit_quantity", models.PositiveIntegerField(default=1)),
                (
                    "package_type",
                    models.CharField(
                        choices=[
                            ("case", "Case"),
                            ("carton", "Carton"),
                            ("bundle", "Bundle"),
                        ],
                        default="case",
                        max_length=20,
                    ),
                ),
                (
                    "selling_type",
                    models.CharField(
                        blank=True,
                        choices=[("retail", "Retail"), ("wholesale", "Wholesale")],
                        default="",
                        max_length=20,
                    ),
                ),
                (
                    "barcode_symbology",
                    models.CharField(
                        choices=[
                            ("code128", "Code 128"),
                            ("ean13", "EAN-13"),
                            ("upca", "UPC-A"),
                        ],
                        default="code128",
                        max_length=20,
                    ),
                ),
                (
                    "product",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="packages",
                        to="inventory.product",
                    ),
                ),
                (
                    "variant",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="packages",
                        to="inventory.productvariant",
                    ),
                ),
            ],
            options={
                "ordering": ["name"],
            },
        ),
        migrations.CreateModel(
            name="LabelPreset",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=shared.models.base.generate_uuid7,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "is_active",
                    models.BooleanField(
                        default=True,
                        help_text="Whether this item is active and usable",
                    ),
                ),
                (
                    "is_published",
                    models.BooleanField(
                        default=True,
                        help_text="Whether this item is published and visible",
                    ),
                ),
                ("name", models.CharField(max_length=100)),
                (
                    "code_type",
                    models.CharField(
                        choices=[("barcode", "Barcode"), ("qrcode", "QR Code")],
                        max_length=20,
                    ),
                ),
                ("width_mm", models.DecimalField(decimal_places=2, max_digits=8)),
                ("height_mm", models.DecimalField(decimal_places=2, max_digits=8)),
                (
                    "symbology",
                    models.CharField(
                        blank=True,
                        choices=[
                            ("code128", "Code 128"),
                            ("ean13", "EAN-13"),
                            ("upca", "UPC-A"),
                        ],
                        default="code128",
                        max_length=20,
                    ),
                ),
                ("is_system", models.BooleanField(default=False)),
            ],
            options={
                "ordering": ["name"],
            },
        ),
        migrations.CreateModel(
            name="ScanProfile",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=shared.models.base.generate_uuid7,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "is_active",
                    models.BooleanField(
                        default=True,
                        help_text="Whether this item is active and usable",
                    ),
                ),
                (
                    "is_published",
                    models.BooleanField(
                        default=True,
                        help_text="Whether this item is published and visible",
                    ),
                ),
                ("name", models.CharField(max_length=100)),
                ("print_fields", models.JSONField(blank=True, default=dict)),
                ("scan_fields", models.JSONField(blank=True, default=dict)),
                (
                    "qr_payload_mode",
                    models.CharField(
                        choices=[("url", "URL"), ("code", "Code")],
                        default="code",
                        max_length=10,
                    ),
                ),
                (
                    "public_base_url",
                    models.CharField(blank=True, default="", max_length=500),
                ),
            ],
            options={
                "ordering": ["name"],
            },
        ),
        migrations.AddField(
            model_name="saleline",
            name="product_package",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                to="inventory.productpackage",
            ),
        ),
        migrations.AddField(
            model_name="stocklevel",
            name="product_package",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="stock_levels",
                to="inventory.productpackage",
            ),
        ),
        migrations.AddConstraint(
            model_name="product",
            constraint=models.UniqueConstraint(
                condition=models.Q(("barcode__gt", "")),
                fields=("barcode",),
                name="uniq_product_barcode_nonempty",
            ),
        ),
        migrations.AddConstraint(
            model_name="productvariant",
            constraint=models.UniqueConstraint(
                condition=models.Q(("barcode__gt", "")),
                fields=("barcode",),
                name="uniq_product_variant_barcode_nonempty",
            ),
        ),
        migrations.AddConstraint(
            model_name="productpackage",
            constraint=models.UniqueConstraint(
                condition=models.Q(("barcode__gt", "")),
                fields=("barcode",),
                name="uniq_product_package_barcode_nonempty",
            ),
        ),
        migrations.AddConstraint(
            model_name="stocklevel",
            constraint=models.UniqueConstraint(
                condition=models.Q(
                    ("location_type", "branch"),
                    ("product_package__isnull", False),
                ),
                fields=("branch", "product_package"),
                name="uniq_branch_stock_product_package",
            ),
        ),
        migrations.RunPython(seed_label_presets, migrations.RunPython.noop),
    ]
