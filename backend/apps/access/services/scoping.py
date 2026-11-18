"""The single rule for role-assignment scoping.

This rule used to exist in three near-identical copies —
``UserRoleSerializer.validate``, ``TenantUserService.replace_roles`` and
``TenantInvitationService`` — which had drifted apart and all shared the same
gap: only ``branch_manager`` was ever required to carry a branch. ``cashier``,
``manager``, ``viewer`` and every custom role could be assigned with no branch,
and a branchless non-admin resolved to an *unrestricted* scope, so those staff
could read every branch in the tenant.

Keeping one implementation is what stops the copies drifting apart again.
"""

from __future__ import annotations

#: Roles that are tenant-wide by design. The tenant admin is the only user that
#: resolves to an unrestricted branch scope, and is deliberately exempt so
#: provisioning can create it before any branch exists.
TENANT_WIDE_ROLE_SLUGS: frozenset[str] = frozenset({"admin"})

#: Roles scoped by warehouse rather than branch.
WAREHOUSE_SCOPED_ROLE_SLUGS: frozenset[str] = frozenset({"warehouse_manager"})


def is_tenant_wide_role(role_slug: str | None) -> bool:
    return (role_slug or "").strip().lower() in TENANT_WIDE_ROLE_SLUGS


def is_warehouse_scoped_role(role_slug: str | None) -> bool:
    return (role_slug or "").strip().lower() in WAREHOUSE_SCOPED_ROLE_SLUGS


def validate_role_scope(
    role_slug: str,
    *,
    branch_id=None,
    warehouse_id=None,
) -> str | None:
    """Validate a role assignment's branch/warehouse pairing.

    Returns ``None`` when the assignment is valid, otherwise a human-readable
    error message suitable for a DRF ``ValidationError``, a ``ValueError`` or
    any other caller.

    The rules are:

    * ``admin`` — tenant-wide, exempt (nothing to scope).
    * ``warehouse_manager`` — requires a warehouse, forbids a branch. Its
      branch scope is then derived from the branches that warehouse serves.
    * every other role — **requires a branch**, forbids a warehouse. This is the
      change that stops a cashier, manager, viewer or custom role from being
      tenant-wide.
    """
    slug = (role_slug or "").strip().lower()
    if slug in TENANT_WIDE_ROLE_SLUGS:
        return None

    if slug in WAREHOUSE_SCOPED_ROLE_SLUGS:
        if warehouse_id in (None, ""):
            return "warehouse_id is required for warehouse_manager assignment."
        if branch_id not in (None, ""):
            return "branch_id is not allowed for warehouse_manager assignment."
        return None

    if branch_id in (None, ""):
        return f"branch_id is required for {slug} assignment."
    if warehouse_id not in (None, ""):
        return f"warehouse_id is not allowed for {slug} assignment."
    return None
