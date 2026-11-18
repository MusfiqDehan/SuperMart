"""Seed predefined tenant roles inside the current tenant schema."""

from django.core.management.base import BaseCommand
from django.db import connection, transaction

from apps.access.models import Role, RolePermission
from apps.tenancy.feature_registry import TENANT_REGISTRY


def _all_feature_keys() -> list[str]:
    keys: list[str] = []
    for group in TENANT_REGISTRY:
        for item in group.get("children", []):
            keys.append(item["key"])
    return keys


PREDEFINED_TENANT_ROLES = {
    "admin": {
        "name": "Admin",
        "description": "Full access to everything in this tenant.",
        "color": "#dc2626",
        "permissions": "FULL_ACCESS",
    },
    "manager": {
        "name": "Manager",
        "description": "Operational manager for PoS and inventory.",
        "color": "#2563eb",
        "permissions": {
            # Core
            "dashboard": "view",
            "pos": "edit",
            "orders": "edit",
            # Inventory
            "inventory": "edit",
            "products": "edit",
            "add_product": "edit",
            "expired_products": "view",
            "low_stocks": "view",
            "categories": "edit",
            "sub_categories": "edit",
            "brands": "edit",
            "units": "edit",
            "variant_attributes": "edit",
            "warranties": "edit",
            "barcodes": "edit",
            "qrcodes": "edit",
            # Stock
            "manage_stocks": "edit",
            "stock_adjustment": "edit",
            "stock_transfer": "edit",
            # Sales
            "online_orders": "edit",
            "pos_orders": "edit",
            "invoices": "edit",
            "sales_returns": "edit",
            "quotations": "edit",
            # Promo
            "coupons": "view",
            "gift_cards": "view",
            "discounts": "view",
            # Purchases
            "purchases": "view",
            "purchase_orders": "view",
            "purchase_returns": "view",
            # Finance
            "expenses": "view",
            "income": "view",
            "bank_accounts": "view",
            "money_transfer": "view",
            "balance_sheet": "view",
            "trial_balance": "view",
            "cash_flow": "view",
            "account_statement": "view",
            # People
            "customers": "edit",
            "billers": "edit",
            "suppliers": "view",
            "stores": "view",
            "warehouses": "view",
            # HRM
            "employees": "edit",
            "departments": "edit",
            "designations": "edit",
            "shifts": "edit",
            "attendance": "edit",
            "leaves": "edit",
            "holidays": "view",
            "payroll": "view",
            # Reports
            "sales_report": "view",
            "purchase_report": "view",
            "inventory_report": "view",
            "invoice_report": "view",
            "supplier_report": "view",
            "customer_report": "view",
            "product_report": "view",
            "expense_report": "view",
            "income_report": "view",
            "tax_report": "view",
            "profit_loss": "view",
            "annual_report": "view",
            # User Management
            "users": "view",
            "user_management": "view",
            # Billing
            "billing": "view",
            # Settings
            "general_settings": "edit",
            "website_settings": "edit",
            "storefront": "edit",
            "ecommerce_products": "edit",
            "ecommerce_orders": "edit",
            "ecommerce_customers": "view",
            "ecommerce_cart": "view",
            "ecommerce_checkout": "edit",
            "ecommerce_wishlist": "view",
            "ecommerce_reviews": "edit",
            "app_settings": "edit",
            "system_settings": "view",
            "financial_settings": "view",
            # Administration
            "permissions": "view",
            # Operations
            "branches": "view",
        },
    },
    "cashier": {
        "name": "Cashier",
        "description": "Point-of-sale operator.",
        "color": "#16a34a",
        "permissions": {
            "dashboard": "view",
            "pos": "edit",
            "orders": "view",
            "inventory": "view",
            "products": "view",
            "customers": "view",
            "online_orders": "view",
            "pos_orders": "view",
            "invoices": "view",
            "sales_returns": "view",
            "branches": "view",
        },
    },
    "viewer": {
        "name": "Viewer",
        "description": "Read-only dashboard access.",
        "color": "#64748b",
        "permissions": {
            "dashboard": "view",
            "inventory": "view",
            "orders": "view",
            "products": "view",
            "expired_products": "view",
            "low_stocks": "view",
            "categories": "view",
            "brands": "view",
            "units": "view",
            "online_orders": "view",
            "pos_orders": "view",
            "invoices": "view",
            "manage_stocks": "view",
            # Reports
            "sales_report": "view",
            "purchase_report": "view",
            "inventory_report": "view",
            "invoice_report": "view",
            "customer_report": "view",
            "product_report": "view",
            "expense_report": "view",
            "income_report": "view",
            "tax_report": "view",
            "profit_loss": "view",
            "annual_report": "view",
            # Finance
            "expenses": "view",
            "income": "view",
            "balance_sheet": "view",
            "trial_balance": "view",
            "cash_flow": "view",
            "branches": "view",
        },
    },
    "branch_manager": {
        "name": "Branch Manager",
        "description": "Manages a single branch.",
        "color": "#0891b2",
        "permissions": {
            # Core
            "dashboard": "view",
            "pos": "edit",
            "orders": "edit",
            # Inventory
            "inventory": "edit",
            "products": "edit",
            "add_product": "edit",
            "expired_products": "view",
            "low_stocks": "view",
            "categories": "edit",
            "sub_categories": "edit",
            "brands": "edit",
            "units": "edit",
            "variant_attributes": "edit",
            "warranties": "edit",
            "barcodes": "edit",
            "qrcodes": "edit",
            # Stock
            "manage_stocks": "edit",
            "stock_adjustment": "edit",
            "stock_transfer": "edit",
            # Sales
            "online_orders": "edit",
            "pos_orders": "edit",
            "invoices": "edit",
            "sales_returns": "edit",
            "quotations": "edit",
            # Purchases
            "purchases": "view",
            "purchase_orders": "view",
            "purchase_returns": "view",
            # People
            "customers": "edit",
            "billers": "edit",
            "suppliers": "view",
            "stores": "view",
            "warehouses": "view",
            # HRM
            "employees": "view",
            "departments": "view",
            "attendance": "view",
            "leaves": "view",
            "holidays": "view",
            # Reports
            "sales_report": "view",
            "purchase_report": "view",
            "inventory_report": "view",
            "invoice_report": "view",
            "supplier_report": "view",
            "customer_report": "view",
            "product_report": "view",
            # Billing
            "billing": "view",
            # Operations
            "branches": "view",
        },
    },
    "warehouse_manager": {
        "name": "Warehouse Manager",
        "description": "Manages warehouse inventory and procurement.",
        "color": "#7c3aed",
        "permissions": {
            "dashboard": "view",
            # Inventory
            "inventory": "edit",
            "products": "view",
            "expired_products": "view",
            "low_stocks": "view",
            "categories": "view",
            "sub_categories": "view",
            "brands": "view",
            "units": "view",
            "variant_attributes": "view",
            "warranties": "view",
            "barcodes": "edit",
            "qrcodes": "edit",
            # Stock
            "manage_stocks": "edit",
            "stock_adjustment": "edit",
            "stock_transfer": "edit",
            # Purchases
            "purchases": "view",
            "purchase_orders": "view",
            "purchase_returns": "view",
            # People
            "suppliers": "view",
            "warehouses": "view",
            # Reports
            "inventory_report": "view",
            "product_report": "view",
            "purchase_report": "view",
            "supplier_report": "view",
            "branches": "view",
        },
    },
}


class Command(BaseCommand):
    help = "Seed predefined tenant roles in the current tenant schema."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Reset role permissions to defaults if they differ.",
        )

    def handle(self, *args, **options):
        schema = connection.schema_name
        if schema == "public":
            self.stdout.write(
                self.style.WARNING("Skipping public schema (no access tables).")
            )
            return

        reset = options["reset"]
        full_access_keys = _all_feature_keys()
        with transaction.atomic():
            for slug, info in PREDEFINED_TENANT_ROLES.items():
                role, created = Role.objects.update_or_create(
                    slug=slug,
                    defaults={
                        "name": info["name"],
                        "description": info["description"],
                        "color": info["color"],
                        "is_system": True,
                    },
                )
                if created:
                    self.stdout.write(self.style.SUCCESS(f"Created role: {slug}"))

                permissions = info["permissions"]
                if permissions == "FULL_ACCESS":
                    permissions = {key: "full" for key in full_access_keys}

                for feature_key, level in permissions.items():
                    obj, perm_created = RolePermission.objects.get_or_create(
                        role=role,
                        feature_key=feature_key,
                        defaults={"permission_level": level},
                    )
                    if not perm_created and reset and obj.permission_level != level:
                        obj.permission_level = level
                        obj.save(update_fields=["permission_level"])
                        self.stdout.write(f"  Reset {feature_key} -> {level}")
                    elif perm_created:
                        self.stdout.write(f"  Added {feature_key} = {level}")
        self.stdout.write(self.style.SUCCESS("Tenant roles seeded."))
