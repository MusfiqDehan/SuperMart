# Generated manually for product branch/warehouse/discount fields

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("branch", "0003_alter_branch_options_branch_address_branch_capacity_and_more"),
        ("inventory", "0010_alter_cashregister_is_active_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="product",
            name="branch",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="products",
                to="branch.branch",
            ),
        ),
        migrations.AddField(
            model_name="product",
            name="warehouse",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="products",
                to="inventory.warehouse",
            ),
        ),
        migrations.AddField(
            model_name="product",
            name="manufacturer",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
        migrations.AddField(
            model_name="product",
            name="discount_type",
            field=models.CharField(
                blank=True,
                choices=[("percentage", "Percentage"), ("cash", "Cash")],
                default="",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="product",
            name="discount_value",
            field=models.DecimalField(decimal_places=2, default=0, max_digits=12),
        ),
    ]
