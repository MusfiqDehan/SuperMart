from django.db import migrations, models

from apps.tenancy.theme_colors import DEFAULT_PRIMARY_COLOR, DEFAULT_SECONDARY_COLOR


def set_initial_platform_branding_flag(apps, schema_editor):
    Tenant = apps.get_model("tenancy", "Tenant")
    for tenant in Tenant.objects.all():
        is_default = (
            (tenant.primary_color or "").upper() == DEFAULT_PRIMARY_COLOR.upper()
            and (tenant.secondary_color or "").upper() == DEFAULT_SECONDARY_COLOR.upper()
        )
        if tenant.uses_platform_branding != is_default:
            tenant.uses_platform_branding = is_default
            tenant.save(update_fields=["uses_platform_branding"])


class Migration(migrations.Migration):
    dependencies = [
        ("tenancy", "0009_domain_created_at_domain_is_custom_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="tenant",
            name="uses_platform_branding",
            field=models.BooleanField(
                default=True,
                help_text="When True, tenant dynamically inherits PlatformSettings primary/secondary colors.",
            ),
        ),
        migrations.RunPython(
            set_initial_platform_branding_flag,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
