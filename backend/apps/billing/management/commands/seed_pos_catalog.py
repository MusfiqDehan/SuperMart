"""Idempotently seed SuperMart PoS product with trial and starter packages."""

from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django_tenants.utils import get_public_schema_name, schema_context

from apps.billing.models import (
    Package,
    PackageFeature,
    PackageRoleLimit,
    PaymentGateway,
    SoftwareProductCategory,
    SoftwareProduct,
)
from apps.tenancy.feature_registry import default_feature_keys
from apps.tenancy.models import Feature

POS_PRODUCT_SLUG = "supermart-pos"
POS_CATEGORY_SLUG = "point-of-sale"

ECOMMERCE_KEYS = [
    "storefront",
    "ecommerce_products",
    "ecommerce_orders",
    "ecommerce_customers",
    "ecommerce_cart",
    "ecommerce_checkout",
    "ecommerce_wishlist",
    "ecommerce_reviews",
]

ESSENTIAL_FEATURE_KEYS = [
    "dashboard",
    "pos",
    "pos_orders",
    "orders",
    "products",
    "customers",
    "branches",
    "inventory",
    "warehouses",
    "barcodes",
    "qrcodes",
    "general_settings",
    "custom_store_name",
    "stock_adjustment",
    "stock_transfer",
    "low_stocks",
    "expired_products",
    *ECOMMERCE_KEYS,
]

ADVANCE_FEATURE_KEYS = default_feature_keys()

PACKAGE_TIERS = {
    "essential": {
        "name": "Essential",
        "description": "Core POS, inventory, and a fixed storefront for growing shops.",
        "price_monthly": Decimal("29.00"),
        "price_yearly": Decimal("290.00"),
        "is_trial": False,
        "is_self_service": True,
        "pricing_model": "fixed",
        "feature_policy": "core",
        "landing_entitled": True,
        "landing_customizable": False,
        "max_branches": 3,
        "max_users": 25,
        "max_custom_roles": 3,
        "max_admins": 2,
        "max_staff": 20,
        "sort_order": 1,
        "is_popular": False,
        "feature_keys": ESSENTIAL_FEATURE_KEYS,
        "role_limits": {"cashier": 10, "manager": 2},
    },
    "advance": {
        "name": "Advance",
        "description": "Every SuperMart feature plus a customizable storefront.",
        "price_monthly": Decimal("79.00"),
        "price_yearly": Decimal("790.00"),
        "is_trial": False,
        "is_self_service": True,
        "pricing_model": "fixed",
        "feature_policy": "all",
        "landing_entitled": True,
        "landing_customizable": True,
        "max_branches": 10,
        "max_users": 100,
        "max_custom_roles": 10,
        "max_admins": 5,
        "max_staff": 80,
        "sort_order": 2,
        "is_popular": True,
        "feature_keys": ADVANCE_FEATURE_KEYS,
        "role_limits": {"cashier": 40, "manager": 8},
    },
    "enterprise": {
        "name": "Enterprise",
        "description": "Unlimited, configurable retail operations with guided onboarding.",
        "price_monthly": Decimal("0.00"),
        "price_yearly": Decimal("0.00"),
        "is_trial": False,
        "is_self_service": False,
        "pricing_model": "custom",
        "feature_policy": "all",
        "landing_entitled": True,
        "landing_customizable": True,
        "max_branches": 0,
        "max_users": 0,
        "max_custom_roles": 0,
        "max_admins": 0,
        "max_staff": 0,
        "sort_order": 3,
        "is_popular": False,
        "feature_keys": ADVANCE_FEATURE_KEYS,
        "role_limits": {},
    },
}

LEGACY_PACKAGE_MAP = {
    "free": "essential",
    "starter": "advance",
    "pro": "advance",
}


class Command(BaseCommand):
    help = (
        "Seed SuperMart PoS product, public packages (essential, advance, enterprise), "
        "and SSLCommerz gateway. Remaps legacy free/starter/pro subscriptions."
    )

    def handle(self, *args, **options):
        with schema_context(get_public_schema_name()), transaction.atomic():
            category = self._upsert(
                SoftwareProductCategory,
                slug=POS_CATEGORY_SLUG,
                defaults={"name": "Point of Sale", "sort_order": 1},
            )
            product = self._upsert(
                SoftwareProduct,
                slug=POS_PRODUCT_SLUG,
                defaults={
                    "name": "SuperMart PoS",
                    "description": "Multi-branch point of sale for retail.",
                    "category": category,
                    "sort_order": 1,
                    "is_active": True,
                    "is_published": True,
                },
            )
            self.stdout.write(self.style.SUCCESS(f"Product: {product.slug}"))

            features = {f.key: f for f in Feature.objects.all()}
            for slug, tier in PACKAGE_TIERS.items():
                package_fields = {
                    k: v
                    for k, v in tier.items()
                    if k not in {"feature_keys", "role_limits"}
                }
                package = self._upsert(
                    Package,
                    slug=slug,
                    defaults={
                        **package_fields,
                        "software_product": product,
                        "is_public": True,
                        "is_active": True,
                    },
                )
                self._sync_package_features(package, tier["feature_keys"], features)
                self._sync_role_limits(package, tier["role_limits"])
                self.stdout.write(f"  Upserted package '{slug}'")

            self._upsert(
                PaymentGateway,
                slug="sslcommerz",
                defaults={
                    "name": "SSLCommerz",
                    "credential_schema": {
                        "store_id": "string",
                        "store_password": "string",
                    },
                    "is_enabled_for_tenants": True,
                    "is_default_for_subscriptions": True,
                    "is_sandbox": True,
                    "sort_order": 1,
                },
            )
            self._upsert(
                PaymentGateway,
                slug="bkash_merchant",
                defaults={
                    "name": "bKash Merchant",
                    "credential_schema": {
                        "app_key": "string",
                        "app_secret": "string",
                        "username": "string",
                        "password": "string",
                    },
                    "is_enabled_for_tenants": False,
                    "is_default_for_subscriptions": False,
                    "is_sandbox": True,
                    "sort_order": 2,
                },
            )
            self._upsert(
                PaymentGateway,
                slug="stripe",
                defaults={
                    "name": "Stripe",
                    "credential_schema": {
                        "publishable_key": "string",
                        "secret_key": "string",
                        "webhook_secret": "string",
                    },
                    "is_enabled_for_tenants": False,
                    "is_default_for_subscriptions": False,
                    "is_sandbox": True,
                    "sort_order": 3,
                },
            )
            self._upsert(
                PaymentGateway,
                slug="bkash_personal",
                defaults={
                    "name": "bKash Personal",
                    "credential_schema": {
                        "phone_number": "string",
                        "account_type": "string",
                    },
                    "is_enabled_for_tenants": False,
                    "is_default_for_subscriptions": False,
                    "is_sandbox": False,
                    "sort_order": 4,
                },
            )
            self.stdout.write(
                self.style.SUCCESS(
                    "SSLCommerz, bKash Merchant, Stripe & bKash Personal gateways seeded."
                )
            )
            self._remap_legacy_packages()

        self.stdout.write(self.style.SUCCESS("PoS catalog seed complete."))

    @staticmethod
    def _upsert(model_class, defaults, **lookup):
        """update_or_create that sees soft-deleted rows and restores them."""
        manager = getattr(model_class, "all_objects", model_class.objects)
        defaults = {**defaults, "is_deleted": False, "deleted_at": None}
        obj, _ = manager.update_or_create(**lookup, defaults=defaults)
        return obj

    def _sync_package_features(self, package, keys, features):
        missing = [k for k in keys if k not in features]
        if missing:
            # Fail loudly: silently dropping unknown keys is what shipped packages
            # that were missing the features their endpoints enforce, producing
            # "random" 403s on some dropdowns but not others.
            raise CommandError(
                f"Package '{package.slug}' references unknown feature keys: "
                + ", ".join(sorted(missing))
                + ". Run `manage.py sync_features` first, or fix the key in "
                "apps.tenancy.feature_registry."
            )
        wanted_ids = {features[k].id for k in keys}
        # `delete()` on these models is a SOFT delete, but `unique_together`
        # (package, feature) is still enforced by Postgres against the retained
        # row. Reading through the default manager hides those rows, so a key
        # dropped from a tier and later restored made `create()` raise
        # IntegrityError and — since entrypoint.sh no longer ignores failures —
        # broke container boot. Look through `all_objects` and restore instead.
        existing = {
            pf.feature_id: pf
            for pf in PackageFeature.all_objects.filter(package=package)
        }
        for feature_id in wanted_ids:
            pf = existing.get(feature_id)
            if pf is None:
                PackageFeature.objects.create(package=package, feature_id=feature_id)
            elif pf.is_deleted:
                pf.restore()
        for feature_id, pf in existing.items():
            if feature_id not in wanted_ids and not pf.is_deleted:
                pf.delete()

    def _sync_role_limits(self, package, limits):
        # Same soft-delete/unique_together hazard as _sync_package_features:
        # unique_together is (package, role_slug).
        existing = {
            rl.role_slug: rl
            for rl in PackageRoleLimit.all_objects.filter(package=package)
        }
        for role_slug, max_users in limits.items():
            rl = existing.get(role_slug)
            if rl is None:
                PackageRoleLimit.objects.create(
                    package=package, role_slug=role_slug, max_users=max_users
                )
            elif rl.is_deleted or rl.max_users != max_users:
                rl.max_users = max_users
                rl.is_deleted = False
                rl.deleted_at = None
                rl.save(
                    update_fields=[
                        "max_users",
                        "is_deleted",
                        "deleted_at",
                        "updated_at",
                    ]
                )

    def _remap_legacy_packages(self):
        from apps.billing.models import TenantProductSubscription
        from apps.tenancy.models import Invitation, Tenant

        new_packages = {p.slug: p for p in Package.objects.filter(slug__in=PACKAGE_TIERS)}
        for legacy_slug, target_slug in LEGACY_PACKAGE_MAP.items():
            target = new_packages.get(target_slug)
            legacy = Package.all_objects.filter(slug=legacy_slug).first()
            if target is None or legacy is None:
                continue
            TenantProductSubscription.objects.filter(package=legacy).update(package=target)
            Tenant.objects.filter(plan=legacy_slug).update(plan=target_slug)
            for invitation in Invitation.objects.filter(used_at__isnull=True):
                metadata = invitation.metadata if isinstance(invitation.metadata, dict) else {}
                if metadata.get("plan") == legacy_slug:
                    metadata["plan"] = target_slug
                    invitation.metadata = metadata
                    invitation.save(update_fields=["metadata"])
            legacy.is_public = False
            legacy.is_active = False
            legacy.save(update_fields=["is_public", "is_active", "updated_at"])
            self.stdout.write(f"  Remapped legacy package '{legacy_slug}' → '{target_slug}'")
