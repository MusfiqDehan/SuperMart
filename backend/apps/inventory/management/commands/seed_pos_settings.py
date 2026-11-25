"""Seed default POS payment methods and configuration in the current tenant schema."""

from django.core.management.base import BaseCommand
from django.db import connection, transaction

from apps.inventory.models import PaymentMethod, POSConfig

DEFAULT_PAYMENT_METHODS = [
    {
        "code": "cash",
        "label": "Cash",
        "icon": "wallet",
        "color": "#16a34a",
        "modal_target": "",
        "width": "full",
        "sort_order": 1,
        "config_schema": {},
        "config": {},
    },
    {
        "code": "card",
        "label": "Card",
        "icon": "credit-card",
        "color": "#2563eb",
        "modal_target": "card-modal",
        "width": "full",
        "sort_order": 2,
        "config_schema": {},
        "config": {},
    },
    {
        "code": "mobile",
        "label": "Mobile Banking",
        "icon": "smartphone",
        "color": "#9333ea",
        "modal_target": "mobile-modal",
        "width": "full",
        "sort_order": 3,
        "config_schema": {"wallet": {"type": "string", "label": "Wallet number"}},
        "config": {},
    },
    {
        "code": "cheque",
        "label": "Cheque",
        "icon": "receipt",
        "color": "#ea580c",
        "modal_target": "cheque-modal",
        "width": "full",
        "sort_order": 4,
        "config_schema": {},
        "config": {},
    },
    {
        "code": "giftcard",
        "label": "Gift Card",
        "icon": "gift",
        "color": "#db2777",
        "modal_target": "giftcard-modal",
        "width": "full",
        "sort_order": 5,
        "config_schema": {},
        "config": {},
    },
    {
        "code": "sslcommerz",
        "label": "SSLCommerz",
        "icon": "globe",
        "color": "#0ea5e9",
        "modal_target": "sslcommerz-modal",
        "width": "full",
        "gateway_slug": "sslcommerz",
        "sort_order": 6,
        "config_schema": {
            "store_id": {"type": "string", "label": "Store ID"},
            "store_password": {
                "type": "string",
                "label": "Store Password",
                "secret": True,
            },
        },
        "config": {},
    },
]


class Command(BaseCommand):
    help = (
        "Seed default tenant-global POS payment methods and the POSConfig "
        "singleton in the current tenant schema."
    )

    def handle(self, *args, **options):
        schema = connection.schema_name
        if schema == "public":
            self.stdout.write(
                self.style.WARNING("Skipping public schema (no POS tables).")
            )
            return

        with transaction.atomic():
            for method in DEFAULT_PAYMENT_METHODS:
                obj, created = PaymentMethod.objects.update_or_create(
                    code=method["code"],
                    branch=None,
                    defaults={
                        "label": method["label"],
                        "icon": method.get("icon", ""),
                        "color": method.get("color", ""),
                        "modal_target": method.get("modal_target", ""),
                        "width": method.get("width", ""),
                        "gateway_slug": method.get("gateway_slug", ""),
                        "config_schema": method.get("config_schema", {}),
                        "config": method.get("config", {}),
                        "is_active": True,
                        "sort_order": method["sort_order"],
                    },
                )
                verb = "Created" if created else "Updated"
                self.stdout.write(f"  {verb} payment method '{method['code']}'")

            config, created = POSConfig.objects.get_or_create(
                defaults={"tax_rate": 0.12, "tax_enabled": True, "currency": "USD"}
            )
            verb = "Created" if created else "Kept"
            self.stdout.write(f"  {verb} POS configuration singleton")

        self.stdout.write(self.style.SUCCESS("POS settings seed complete."))
