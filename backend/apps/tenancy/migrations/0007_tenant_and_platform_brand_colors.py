from django.db import migrations, models

import apps.tenancy.theme_colors


class Migration(migrations.Migration):

    dependencies = [
        ("tenancy", "0006_tenant_landing_page_enabled_by_default"),
    ]

    operations = [
        migrations.AddField(
            model_name="platformsettings",
            name="primary_color",
            field=models.CharField(
                default=apps.tenancy.theme_colors.DEFAULT_PRIMARY_COLOR,
                help_text="Platform accent color as #RRGGBB.",
                max_length=7,
                validators=[apps.tenancy.theme_colors.hex_color_validator],
            ),
        ),
        migrations.AddField(
            model_name="platformsettings",
            name="secondary_color",
            field=models.CharField(
                default=apps.tenancy.theme_colors.DEFAULT_SECONDARY_COLOR,
                help_text="Platform supporting color as #RRGGBB.",
                max_length=7,
                validators=[apps.tenancy.theme_colors.hex_color_validator],
            ),
        ),
        migrations.AddField(
            model_name="tenant",
            name="primary_color",
            field=models.CharField(
                default=apps.tenancy.theme_colors.DEFAULT_PRIMARY_COLOR,
                help_text="Tenant accent color as #RRGGBB. Drives buttons, links, and POS highlights.",
                max_length=7,
                validators=[apps.tenancy.theme_colors.hex_color_validator],
            ),
        ),
        migrations.AddField(
            model_name="tenant",
            name="secondary_color",
            field=models.CharField(
                default=apps.tenancy.theme_colors.DEFAULT_SECONDARY_COLOR,
                help_text="Tenant supporting color as #RRGGBB. Drives text, surfaces, and dark-theme mix.",
                max_length=7,
                validators=[apps.tenancy.theme_colors.hex_color_validator],
            ),
        ),
    ]
