"""The navigation contract: what each role may actually see.

This is the executable form of "only permitted features and menus should be
displayed". The client used to re-derive visibility from `access/me` plus a
static tree, and every nav bug found in the audit came from that re-derivation
drifting: a `pos:view` user was shown POS and then permanently denied by the
route guard, a manager with a real `expenses: full` grant could never see
Finance, and the client's package fallback list was missing 8 HRM keys.

These tests assert the *server* is the authority: the tree comes back already
filtered, empty branches are dropped, and a menu entry is never advertised below
the level the route behind it requires.
"""

from decimal import Decimal

import pytest
from django.db import connection
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework.test import APIClient

from apps.access.models import Role, RolePermission, UserRole
from apps.branch.models import Branch
from apps.tenancy.models import Tenant
from apps.tenancy.nav_registry import (
    TENANT_NAV_TREE,
    TENANT_ROUTE_RULES,
    all_tenant_feature_keys,
)
from apps.tenancy.services.features import set_tenant_features

HOST = "test-tenant.localhost"
ALL_FEATURES = [
    "dashboard",
    "pos",
    "pos_orders",
    "products",
    "add_product",
    "inventory",
    "warehouses",
    "branches",
    "customers",
    "stock_adjustment",
    "stock_transfer",
    "permissions",
    "general_settings",
    "website_settings",
    "expenses",
    "income",
    "payroll",
    "employees",
    "ecommerce_orders",
    "ecommerce_products",
]


def _labels(nodes) -> set[str]:
    """Every label in a filtered tree, sections and leaves alike."""
    out: set[str] = set()
    for node in nodes:
        out.add(node["label"])
        out |= _labels(node.get("children") or [])
    return out


def _leaf_paths(nodes) -> set[str]:
    out: set[str] = set()
    for node in nodes:
        if node.get("route"):
            out.add(node["route"])
        out |= _leaf_paths(node.get("children") or [])
    return out


@pytest.fixture
def nav_env(tenant_domain, tenant_schema, public_schema):
    """A tenant with everything enabled and a branch-scoped user to grant to."""
    with schema_context(get_public_schema_name()):
        set_tenant_features(Tenant.objects.get(pk=tenant_schema.pk), set(ALL_FEATURES))
    connection.set_tenant(tenant_schema)
    branch = Branch.objects.get_or_create(name="Nav Branch", code="NAV")[0]
    return {"branch": branch, "schema": tenant_schema}


def _staff(email: str, branch, grants: dict[str, str]) -> "object":
    from django.contrib.auth import get_user_model

    User = get_user_model()
    user = User.objects.create_user(email=email, password="TestPass1!")
    for feature_key, level in grants.items():
        role, _ = Role.objects.get_or_create(
            slug=f"nav_{feature_key}_{level}",
            defaults={"name": f"Nav {feature_key}", "is_system": False},
        )
        RolePermission.objects.get_or_create(
            role=role,
            feature_key=feature_key,
            defaults={"permission_level": level},
        )
        UserRole.objects.get_or_create(
            user_id=user.id,
            role=role,
            defaults={"user_email": user.email, "branch": branch},
        )
    return user


def _nav(client, user):
    client.force_authenticate(user=user)
    response = client.get("/api/v1/access/navigation/", HTTP_HOST=HOST)
    assert response.status_code == 200, response.data
    return response.data["data"]


@pytest.mark.django_db
def test_navigation_is_filtered_to_the_callers_grants(nav_env):
    """A cashier sees POS-adjacent surfaces and nothing privileged."""
    user = _staff(
        "nav-cashier@test",
        nav_env["branch"],
        {"pos": "view", "pos_orders": "view", "dashboard": "view", "products": "view"},
    )
    data = _nav(APIClient(), user)
    labels = _labels(data["nav"])

    assert "POS Orders" in labels
    assert "Products" in labels
    # Nothing the cashier was not granted.
    assert "Finance & accounting" not in labels
    assert "Administration" not in labels
    assert "Settings" not in labels
    assert "Payroll" not in labels


@pytest.mark.django_db
def test_ungranted_features_are_absent_entirely(nav_env):
    user = _staff("nav-min@test", nav_env["branch"], {"dashboard": "view"})
    data = _nav(APIClient(), user)
    labels = _labels(data["nav"])

    for forbidden in (
        "Finance & accounting",
        "Purchasing",
        "Ecommerce",
        "Team & payroll",
        "Administration",
        "Settings",
    ):
        assert forbidden not in labels, forbidden


@pytest.mark.django_db
def test_pos_requires_edit_so_a_view_only_user_is_not_shown_it(nav_env):
    """The registry needs `pos:edit`; showing POS at `view` was a dead end."""
    viewer = _staff("nav-posview@test", nav_env["branch"], {"pos": "view"})
    paths = _leaf_paths(_nav(APIClient(), viewer)["nav"])
    assert "/pos" not in paths

    editor = _staff("nav-posedit@test", nav_env["branch"], {"pos": "edit"})
    paths = _leaf_paths(_nav(APIClient(), editor)["nav"])
    assert "/pos" in paths


@pytest.mark.django_db
def test_manager_with_a_finance_grant_sees_finance(nav_env):
    """Previously hidden behind an `owner` role tag regardless of the grant."""
    user = _staff("nav-fin@test", nav_env["branch"], {"expenses": "full", "income": "view"})
    labels = _labels(_nav(APIClient(), user)["nav"])
    assert "Finance & accounting" in labels
    assert "Expenses" in labels


@pytest.mark.django_db
def test_advertised_level_matches_the_route_behind_it(nav_env):
    """A nav entry must never imply less than its route requires."""
    user = _staff("nav-lvl@test", nav_env["branch"], {"pos": "view", "add_product": "view"})
    data = _nav(APIClient(), user)

    for section in data["nav"]:
        stack = list(section.get("children") or [])
        while stack:
            node = stack.pop()
            route = node.get("route")
            if route and node.get("feature_key"):
                rule = TENANT_ROUTE_RULES.get(route)
                if rule:
                    assert node["required_level"] == rule["level"], route
            stack.extend(node.get("children") or [])


@pytest.mark.django_db
def test_routes_map_is_complete_and_unfiltered(nav_env):
    """The guard needs the full requirement map, not only the visible entries."""
    user = _staff("nav-routes@test", nav_env["branch"], {"dashboard": "view"})
    data = _nav(APIClient(), user)

    assert set(data["routes"]) == set(TENANT_ROUTE_RULES)
    assert data["routes"]["/pos"] == {"feature_key": "pos", "level": "edit"}


@pytest.mark.django_db
def test_package_excluded_features_are_dropped_even_for_an_admin(nav_env):
    """The package gate runs before the admin bypass, as `user_can()` does."""
    from apps.access.models import Role as R

    from shared.cache.helpers import invalidate_tenant_features

    with schema_context(get_public_schema_name()):
        set_tenant_features(
            Tenant.objects.get(pk=nav_env["schema"].pk), {"pos", "dashboard"}
        )
    invalidate_tenant_features(nav_env["schema"].pk)

    with schema_context(nav_env["schema"].schema_name):
        connection.set_tenant(nav_env["schema"])
        admin_role, _ = R.objects.get_or_create(
            slug="admin", defaults={"name": "Admin", "is_system": True}
        )
        from django.contrib.auth import get_user_model

        admin = get_user_model().objects.create_user(
            email="nav-admin@test", password="TestPass1!"
        )
        UserRole.objects.create(
            user_id=admin.id, user_email=admin.email, role=admin_role
        )

        labels = _labels(_nav(APIClient(), admin)["nav"])
        assert "Payroll" not in labels
        assert "Finance & accounting" not in labels


@pytest.mark.django_db
def test_every_nav_feature_key_is_a_known_registry_key(nav_env):
    """Guards against the nav referencing a key the RBAC catalog never had."""
    from apps.tenancy.feature_registry import PERMISSION_KEYS, default_feature_keys

    known = set(default_feature_keys()) | set(PERMISSION_KEYS)
    unknown = all_tenant_feature_keys() - known
    assert not unknown, f"nav references unknown feature keys: {sorted(unknown)}"


@pytest.mark.django_db
def test_registry_shape_is_sane():
    """The tree the endpoint walks is non-trivial and fully addressable."""
    assert len(TENANT_NAV_TREE) >= 5
    assert len(TENANT_ROUTE_RULES) >= 50
    for path, rule in TENANT_ROUTE_RULES.items():
        assert path.startswith("/"), path
        assert rule["level"] in {"view", "edit", "full"}, path
