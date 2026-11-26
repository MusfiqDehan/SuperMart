from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.operations import TrigramExtension
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("inventory", "0014_remove_stocklevel_uniq_branch_stock_product_no_variant_and_more"),
    ]

    operations = [
        TrigramExtension(),
        migrations.AddIndex(
            model_name="sale",
            index=models.Index(
                fields=["branch", "status", "created_at"],
                name="inv_sale_branch_status_created",
            ),
        ),
        migrations.AddIndex(
            model_name="sale",
            index=models.Index(
                fields=["status", "created_at"],
                name="inv_sale_status_created",
            ),
        ),
        migrations.AddIndex(
            model_name="stocklevel",
            index=models.Index(
                fields=["branch", "product"],
                name="inv_stock_branch_product",
            ),
        ),
        migrations.AddIndex(
            model_name="stockmovement",
            index=models.Index(
                fields=["stock_level", "created_at"],
                name="inv_move_stock_created",
            ),
        ),
        migrations.AddIndex(
            model_name="stockmovement",
            index=models.Index(
                fields=["reference_type", "reference_id"],
                name="inv_move_reference",
            ),
        ),
        migrations.AddIndex(
            model_name="product",
            index=GinIndex(
                fields=["name"],
                name="inv_product_name_trgm",
                opclasses=["gin_trgm_ops"],
            ),
        ),
        migrations.AddIndex(
            model_name="product",
            index=GinIndex(
                fields=["sku"],
                name="inv_product_sku_trgm",
                opclasses=["gin_trgm_ops"],
            ),
        ),
        migrations.AddIndex(
            model_name="product",
            index=GinIndex(
                fields=["barcode"],
                name="inv_product_barcode_trgm",
                opclasses=["gin_trgm_ops"],
            ),
        ),
        migrations.AddIndex(
            model_name="customer",
            index=GinIndex(
                fields=["name"],
                name="inv_customer_name_trgm",
                opclasses=["gin_trgm_ops"],
            ),
        ),
        migrations.AddIndex(
            model_name="customer",
            index=GinIndex(
                fields=["phone"],
                name="inv_customer_phone_trgm",
                opclasses=["gin_trgm_ops"],
            ),
        ),
    ]
