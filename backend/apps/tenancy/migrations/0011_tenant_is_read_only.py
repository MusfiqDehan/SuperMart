from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("tenancy", "0010_tenant_uses_platform_branding"),
    ]

    operations = [
        migrations.AddField(
            model_name="tenant",
            name="is_read_only",
            field=models.BooleanField(
                default=False,
                help_text="When True, tenant can only read data; all create/update/patch/delete operations are blocked.",
            ),
        ),
    ]
