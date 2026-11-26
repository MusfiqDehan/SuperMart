from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("inventory", "0011_product_branch_warehouse_discount"),
    ]

    operations = [
        migrations.AddField(
            model_name="posconfig",
            name="scan_sound_enabled",
            field=models.BooleanField(
                default=True,
                help_text="Play audio feedback after barcode scans on POS.",
            ),
        ),
        migrations.AddField(
            model_name="posbranchconfig",
            name="scan_sound_enabled",
            field=models.BooleanField(
                blank=True,
                help_text="Override tenant scan sound setting for this branch.",
                null=True,
            ),
        ),
    ]
