from django.db import migrations, models


def enable_landing_page_for_existing_tenants(apps, schema_editor):
    """Backfill: every tenant created before this default flipped should also
    get the public landing page, not just newly-registered ones."""
    Tenant = apps.get_model("tenancy", "Tenant")
    Tenant.objects.filter(landing_page_enabled=False).update(landing_page_enabled=True)


def noop_reverse(apps, schema_editor):
    # Intentionally a no-op: reversing would disable landing pages for every
    # tenant, including ones that enabled it independently of this migration.
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("tenancy", "0005_add_max_roles_and_tenant_invite_token_type"),
    ]

    operations = [
        migrations.AlterField(
            model_name="tenant",
            name="landing_page_enabled",
            field=models.BooleanField(default=True),
        ),
        migrations.RunPython(
            enable_landing_page_for_existing_tenants, noop_reverse
        ),
    ]
