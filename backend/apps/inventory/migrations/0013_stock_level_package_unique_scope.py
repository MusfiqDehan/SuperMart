# Generated manually — package stock rows must not collide with base product stock.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("inventory", "0012_posconfig_scan_sound_enabled"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="stocklevel",
            name="uniq_branch_stock_product_no_variant",
        ),
        migrations.RemoveConstraint(
            model_name="stocklevel",
            name="uniq_warehouse_stock_product_no_variant",
        ),
        migrations.AddConstraint(
            model_name="stocklevel",
            constraint=models.UniqueConstraint(
                condition=models.Q(
                    ("location_type", "branch"),
                    ("variant__isnull", True),
                    ("product_package__isnull", True),
                ),
                fields=("branch", "product"),
                name="uniq_branch_stock_product_no_variant",
            ),
        ),
        migrations.AddConstraint(
            model_name="stocklevel",
            constraint=models.UniqueConstraint(
                condition=models.Q(
                    ("location_type", "warehouse"),
                    ("variant__isnull", True),
                    ("product_package__isnull", True),
                ),
                fields=("warehouse", "product"),
                name="uniq_warehouse_stock_product_no_variant",
            ),
        ),
    ]
