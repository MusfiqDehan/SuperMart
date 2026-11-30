from django.db import migrations


NEW_PRIMARY = "#7C3AED"
NEW_SECONDARY = "#1E1B4B"
OLD_PRIMARY = "#0AC79E"
OLD_SECONDARY = "#212B36"


def forwards(apps, schema_editor):
    Tenant = apps.get_model("tenancy", "Tenant")
    PlatformSettings = apps.get_model("tenancy", "PlatformSettings")
    Tenant.objects.filter(primary_color__iexact=OLD_PRIMARY).update(primary_color=NEW_PRIMARY)
    Tenant.objects.filter(secondary_color__iexact=OLD_SECONDARY).update(
        secondary_color=NEW_SECONDARY
    )
    PlatformSettings.objects.filter(primary_color__iexact=OLD_PRIMARY).update(
        primary_color=NEW_PRIMARY
    )
    PlatformSettings.objects.filter(secondary_color__iexact=OLD_SECONDARY).update(
        secondary_color=NEW_SECONDARY
    )


class Migration(migrations.Migration):

    dependencies = [
        ("tenancy", "0007_tenant_and_platform_brand_colors"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
