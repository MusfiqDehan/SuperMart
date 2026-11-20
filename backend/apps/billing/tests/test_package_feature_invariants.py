"""Invariants tying enforced feature keys to the registry and seeded packages.

The "random" production 403s on the add-product dropdowns came from a silent drift
between three lists that must agree:

1. the keys views enforce via HasFeaturePermission / HasAnyFeaturePermission,
2. the keys that exist in apps.tenancy.feature_registry,
3. the keys seeded onto billing packages.

user_can() checks the tenant's package BEFORE the tenant-admin bypass, so a key in
(1) but missing from (3) 403s that endpoint for every user on that tier -- including
the owner -- while sibling endpoints gated on a seeded key keep returning 200. These
tests fail the build instead of letting that ship.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from django.core.management import call_command
from django_tenants.utils import get_public_schema_name, schema_context

from apps.billing.management.commands.seed_pos_catalog import PACKAGE_TIERS
from apps.billing.models import Package
from apps.tenancy.feature_registry import (
    PACKAGE_GATED_KEYS,
    PERMISSION_KEYS,
    ROLE_ONLY_KEYS,
    default_feature_keys,
)

BACKEND_ROOT = Path(__file__).resolve().parents[3]
SOURCE_ROOTS = (BACKEND_ROOT / "apps", BACKEND_ROOT / "shared")
FEATURE_PERMISSION_CLASSES = {"HasFeaturePermission", "HasAnyFeaturePermission"}

#: Keys that are not enforced by a `HasFeaturePermission.require(...)` call but
#: by the storefront capability gate instead. `storefront_is_publicly_available`
#: (`apps/ecommerce/services/access.py`) requires `tenant_has_feature("storefront")`
#: and every public storefront endpoint — cart, checkout, orders, reviews — calls
#: it through `_guard_storefront`. So the whole storefront surface is package-gated
#: without any of those endpoints naming a per-feature permission.
#:
#: `ecommerce_checkout` used to "match" the enforced set only because
#: `AdminStorefrontSettingsView` was gated on it in error; correcting that key to
#: `storefront` exposed the key as being enforced indirectly. Declaring the
#: relationship here keeps the invariant honest instead of re-introducing the
#: wrong permission.
INDIRECTLY_ENFORCED_KEYS = {"ecommerce_checkout"}
INDIRECTLY_ENFORCED_VIA = "storefront_is_publicly_available -> storefront"


def _enforced_feature_keys() -> set[str]:
    """Collect every feature key passed to a feature-permission factory.

    Source-level (AST) rather than URLconf introspection on purpose: many views build
    their permissions inside get_permissions(), so the classes never appear in a
    class-level permission_classes attribute and URL walking would miss them.
    """
    keys: set[str] = set()
    for root in SOURCE_ROOTS:
        for path in root.rglob("*.py"):
            if "/tests/" in str(path) or path.name.startswith("test_"):
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                if not isinstance(func, ast.Attribute) or func.attr != "require":
                    continue
                owner = func.value
                owner_name = (
                    owner.id
                    if isinstance(owner, ast.Name)
                    else owner.attr if isinstance(owner, ast.Attribute) else None
                )
                if owner_name not in FEATURE_PERMISSION_CLASSES:
                    continue
                # Signatures differ: HasFeaturePermission.require(key, level="view")
                # takes the level as a second positional, while
                # HasAnyFeaturePermission.require(*keys, level="view") is
                # keyword-only, so every positional there is a feature key.
                args = (
                    node.args[:1] if owner_name == "HasFeaturePermission" else node.args
                )
                for arg in args:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        keys.add(arg.value)
    return keys


def test_enforced_keys_are_discoverable():
    """Guard the collector itself -- a silent zero would make every test vacuous."""
    enforced = _enforced_feature_keys()
    assert len(enforced) >= 10, f"AST scan found suspiciously few keys: {enforced}"


def test_enforced_keys_match_declared_package_gated_keys():
    """PACKAGE_GATED_KEYS must mirror what views really require."""
    enforced = _enforced_feature_keys() | INDIRECTLY_ENFORCED_KEYS
    assert enforced == set(PACKAGE_GATED_KEYS), (
        "Feature keys enforced by views drifted from "
        "feature_registry.PACKAGE_GATED_KEYS.\n"
        f"  enforced but not declared: {sorted(enforced - set(PACKAGE_GATED_KEYS))}\n"
        f"  declared but not enforced: {sorted(set(PACKAGE_GATED_KEYS) - enforced)}"
    )


def test_indirectly_enforced_keys_are_really_indirectly_enforced():
    """Keep the escape hatch honest: each key must trace to a real gate.

    Without this, a key could be added to INDIRECTLY_ENFORCED_KEYS and the
    invariant above would pass while nothing enforced it anywhere.
    """
    services = (BACKEND_ROOT / "apps/ecommerce/services/access.py").read_text(
        encoding="utf-8"
    )
    for key in INDIRECTLY_ENFORCED_KEYS:
        assert f"tenant_has_feature(tenant, \"{key}\")" not in services, (
            f"{key} is now enforced directly; drop it from "
            "INDIRECTLY_ENFORCED_KEYS and let the AST scan find it."
        )
    assert 'tenant_has_feature(tenant, "storefront")' in services, INDIRECTLY_ENFORCED_VIA


def test_every_enforced_key_exists_in_registry():
    """A key no Feature row backs can never be granted or seeded."""
    registry_keys = set(default_feature_keys())
    unknown = _enforced_feature_keys() - registry_keys
    assert (
        not unknown
    ), f"Views enforce feature keys missing from TENANT_REGISTRY: {sorted(unknown)}"


def test_role_only_and_permission_keys_exist_in_registry():
    registry_keys = set(default_feature_keys())
    assert set(ROLE_ONLY_KEYS) <= registry_keys
    assert set(PERMISSION_KEYS) <= registry_keys


@pytest.mark.parametrize("slug", sorted(PACKAGE_TIERS))
def test_seeded_tier_keys_exist_in_registry(slug):
    registry_keys = set(default_feature_keys())
    unknown = set(PACKAGE_TIERS[slug]["feature_keys"]) - registry_keys
    assert (
        not unknown
    ), f"Package '{slug}' seeds unknown feature keys: {sorted(unknown)}"


@pytest.mark.django_db
def test_top_tier_package_covers_every_enforced_key(public_schema):
    """The highest tier must never 403 on a feature the API enforces."""
    with schema_context(get_public_schema_name()):
        call_command("sync_features")
        call_command("seed_pos_catalog")

        advance = Package.objects.get(slug="advance")
        seeded = {
            pf.feature.key for pf in advance.package_features.select_related("feature")
        }

    missing = set(PACKAGE_GATED_KEYS) - seeded
    assert not missing, (
        "Top-tier package 'advance' is missing enforced feature keys "
        f"(every tenant on it would 403 on those endpoints): {sorted(missing)}"
    )


@pytest.mark.django_db
def test_trial_tier_covers_the_add_product_flow(public_schema):
    """Regression guard for the reported bug: trial dropdowns must all resolve.

    Categories/brands/units/warranties/variant-attributes gate on `products`,
    warehouses and suppliers on `inventory`, the branch picker on `branches`.
    Missing any one of these is what made "one dropdown work, another not".
    """
    with schema_context(get_public_schema_name()):
        call_command("sync_features")
        call_command("seed_pos_catalog")

        trial = Package.objects.get(slug="essential")
        seeded = {
            pf.feature.key for pf in trial.package_features.select_related("feature")
        }

    required = {"products", "inventory", "warehouses", "branches", "pos", "dashboard"}
    assert (
        required <= seeded
    ), f"Essential package is missing add-product keys: {sorted(required - seeded)}"


@pytest.mark.django_db
def test_seeding_rejects_unknown_feature_keys(public_schema, monkeypatch):
    """_sync_package_features must fail loudly, not silently drop typos."""
    from django.core.management.base import CommandError

    from apps.billing.management.commands import seed_pos_catalog as module

    broken = {
        slug: {**tier, "feature_keys": list(tier["feature_keys"]) + ["not_a_real_key"]}
        for slug, tier in PACKAGE_TIERS.items()
    }
    monkeypatch.setattr(module, "PACKAGE_TIERS", broken)

    with schema_context(get_public_schema_name()):
        call_command("sync_features")
        with pytest.raises(CommandError, match="not_a_real_key"):
            call_command("seed_pos_catalog")


@pytest.mark.django_db
def test_reseeding_restores_soft_deleted_package_features(public_schema):
    """Re-seeding must survive rows that a previous seed soft-deleted.

    `BaseModel.delete()` only flips `is_deleted`, but the (package, feature)
    unique constraint still applies to the retained row. Dropping a key from a
    tier and later restoring it therefore made the seeder raise IntegrityError,
    which — with `|| true` removed from entrypoint.sh — broke container boot.
    """
    from apps.billing.models import PackageFeature

    with schema_context(get_public_schema_name()):
        call_command("sync_features")
        call_command("seed_pos_catalog")

        package = Package.objects.get(slug="essential")
        victim = package.package_features.first()
        feature_id = victim.feature_id
        victim.delete()  # soft delete: row stays, constraint still binds

        assert PackageFeature.all_objects.filter(
            package=package, feature_id=feature_id, is_deleted=True
        ).exists()

        call_command("seed_pos_catalog")  # must not raise IntegrityError

        rows = PackageFeature.all_objects.filter(package=package, feature_id=feature_id)
        assert rows.count() == 1, "seeder duplicated the row instead of restoring it"
        assert not rows.first().is_deleted, "soft-deleted feature was not restored"


@pytest.mark.django_db
def test_reseeding_restores_soft_deleted_role_limits(public_schema):
    """Same soft-delete hazard on PackageRoleLimit's (package, role_slug) key."""
    from apps.billing.models import PackageRoleLimit

    with schema_context(get_public_schema_name()):
        call_command("sync_features")
        call_command("seed_pos_catalog")

        package = Package.objects.get(slug="advance")
        victim = package.role_limits.first()
        role_slug = victim.role_slug
        victim.delete()

        call_command("seed_pos_catalog")

        rows = PackageRoleLimit.all_objects.filter(package=package, role_slug=role_slug)
        assert rows.count() == 1
        assert not rows.first().is_deleted


@pytest.mark.django_db
def test_seeded_tiers_are_ordered_by_price(public_schema):
    """sort_order drives the public pricing page; it must follow price."""
    with schema_context(get_public_schema_name()):
        call_command("sync_features")
        call_command("seed_pos_catalog")

        tiers = list(
            Package.objects.filter(
                is_public=True, is_active=True, is_self_service=True
            ).order_by("sort_order", "name")
        )

    prices = [t.price_monthly for t in tiers]
    assert prices == sorted(
        prices
    ), "Self-service packages are not ordered cheapest-first: " + ", ".join(
        f"{t.slug}={t.price_monthly}" for t in tiers
    )
    assert (
        sum(1 for t in tiers if t.is_popular) == 1
    ), "Exactly one tier should carry the pricing-page highlight"
