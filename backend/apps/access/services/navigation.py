"""Build the navigation a user is actually allowed to see.

The nav tree and route rules live in `apps/tenancy/nav_registry.py`. This module
is the only place that decides which parts of them a given user gets, so the
clients never have to re-derive visibility from roles and feature lists — which
is where the drift came from.

Filtering is fail-closed by construction: a node survives only if the server
positively affirms it, and any branch that empties out is dropped entirely rather
than rendered empty. Package gating is applied here exactly as `user_can()` does
it, including for tenant admins, because the package is checked *before* the admin
bypass — advertising a menu the API will 403 on is the failure mode this
replaces.
"""

from __future__ import annotations

from apps.tenancy.nav_registry import (
    PLATFORM_NAV_TREE,
    PLATFORM_ROUTE_RULES,
    TENANT_NAV_TREE,
    TENANT_ROUTE_RULES,
    NavNode,
)


def _node_passes(node: NavNode, can_access, route_levels: dict[str, str]) -> bool:
    """Does this node's own feature key clear the bar?

    Sections frequently carry a ``feature_key`` of their own (the "App Settings"
    group is ``app_settings``). Checking only the leaves let a group survive on
    the strength of an unrelated descendant, which is exactly how "App Settings"
    used to appear for a cashier holding only ``pos``. A group with a key must
    clear that key *and* keep at least one child.
    """
    feature_key = node.get("feature_key")
    if not feature_key:
        # A pure grouping node has nothing to authorize; its children decide.
        return True
    route = node.get("route")
    level = node.get("required_level") or route_levels.get(route) or "view"
    return can_access(feature_key, level)


def _filter_nodes(
    nodes: list[NavNode],
    can_access,
    route_levels: dict[str, str],
) -> list[NavNode]:
    """Keep the nodes ``can_access`` affirms, pruning branches that empty out."""
    kept: list[NavNode] = []
    for node in nodes:
        if node.get("always_visible"):
            kept.append(dict(node))
            continue

        if not _node_passes(node, can_access, route_levels):
            continue

        children = node.get("children")
        if children:
            filtered_children = _filter_nodes(children, can_access, route_levels)
            if not filtered_children:
                # An empty section is worse than a missing one: it reads as
                # "nothing to do here" rather than "not permitted".
                continue
            kept.append({**node, "children": filtered_children})
            continue

        if not node.get("feature_key") or not node.get("route"):
            # A leaf with no feature key is template filler with nothing behind
            # it; the old client filter hid these for the same reason.
            continue

        level = node.get("required_level") or route_levels.get(node["route"]) or "view"
        kept.append({**node, "required_level": level})
    return kept


def _build(tree, rules, can_access) -> dict:
    route_levels = {path: rule["level"] for path, rule in rules.items()}
    return {
        "nav": _filter_nodes(tree, can_access, route_levels),
        "routes": {path: dict(rule) for path, rule in rules.items()},
    }


def build_tenant_navigation(user, tenant=None) -> dict:
    """Return ``{nav, routes}`` for a tenant user.

    ``routes`` is the complete path -> requirement map, not the filtered one: the
    client route guard needs to know what a path *requires* so it can apply the
    same check itself, and it fails closed on anything absent.
    """
    from apps.access.services.permissions import get_effective_permission_map
    from apps.tenancy.models import PERMISSION_HIERARCHY
    from apps.tenancy.services import tenant_has_feature

    effective = get_effective_permission_map(user, tenant)
    is_admin = _is_tenant_admin(user)
    resolved_tenant = tenant or _current_tenant(user)

    def can_access(feature_key: str, level: str) -> bool:
        if resolved_tenant is not None and not tenant_has_feature(
            resolved_tenant, feature_key
        ):
            return False
        if is_admin:
            return True
        actual = PERMISSION_HIERARCHY.get(effective.get(feature_key, "none"), 0)
        return actual >= PERMISSION_HIERARCHY.get(level, 0)

    return _build(TENANT_NAV_TREE, TENANT_ROUTE_RULES, can_access)


def build_platform_navigation(user) -> dict:
    """Return ``{nav, routes}`` for a platform operator (public schema)."""
    from apps.tenancy.models import PERMISSION_HIERARCHY
    from apps.tenancy.services.platform_permissions import PlatformPermissionService

    effective = PlatformPermissionService.get_permission_map(user)

    def can_access(feature_key: str, level: str) -> bool:
        actual = PERMISSION_HIERARCHY.get(effective.get(feature_key, "none"), 0)
        return actual >= PERMISSION_HIERARCHY.get(level, 0)

    return _build(PLATFORM_NAV_TREE, PLATFORM_ROUTE_RULES, can_access)


def _is_tenant_admin(user) -> bool:
    from shared.tenancy.helpers import is_tenant_admin_user

    return is_tenant_admin_user(user)


def _current_tenant(user):
    from apps.access.services.permissions import _resolve_current_tenant

    return _resolve_current_tenant() or getattr(user, "tenant", None)
