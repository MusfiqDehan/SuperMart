from __future__ import annotations

from uuid import UUID

from django.db.models import Q

from apps.access.models import UserRole
from shared.responses.error_codes import ErrorCode
from shared.responses.exceptions import DomainAPIException


def user_has_tenant_admin_role(user) -> bool:
    if not (user and user.is_authenticated):
        return False
    return UserRole.objects.filter(user_id=user.id, role__slug="admin").exists()


# Cache attribute on the request's user instance. Deliberately per-instance rather
# than a module-level/lru_cache: a process-wide cache would leak across tenant
# schemas, and the user object lives exactly as long as the request does.
_ADMIN_CACHE_ATTR = "_supermart_is_tenant_admin"


def is_tenant_admin_user(user) -> bool:
    """Whether the user holds the tenant 'admin' role, memoized per request.

    Every permission check and every branch-scoping call asks this, so a single
    dashboard request issued this same query 15-20 times.
    """
    if not (user and user.is_authenticated):
        return False
    cached = getattr(user, _ADMIN_CACHE_ATTR, None)
    if cached is None:
        cached = user_has_tenant_admin_role(user)
        try:
            setattr(user, _ADMIN_CACHE_ATTR, cached)
        except AttributeError:  # exotic user objects that forbid attribute writes
            pass
    return cached


_SCOPE_CACHE_ATTR = "_supermart_branch_scope_ids"
_WAREHOUSE_SCOPE_CACHE_ATTR = "_supermart_warehouse_scope_ids"
_SCOPE_MISSING = object()


def _role_scoped_ids(user, lookup: str, values: str | None = None):
    """Collect distinct ids reachable from a user's role assignments.

    ``lookup`` is the relation to filter on and ``values`` the relation to
    select, which differ only when traversing a join — e.g. the branches a
    user's assigned warehouses serve is
    ``lookup="warehouse__branches", values="warehouse__branches__id"``.
    """
    values = values or lookup
    return list(
        UserRole.objects.filter(user_id=user.id, **{f"{lookup}__isnull": False})
        .values_list(values, flat=True)
        .distinct()
    )


def get_user_branch_scope_ids(user):
    """Return branch IDs the user may access, or None if unrestricted.

    Every non-admin is branch scoped. The union combines branches held directly
    on a ``UserRole`` with the branches served by any warehouse the user manages,
    so a ``warehouse_manager`` is scoped by what their warehouse supplies rather
    than being left tenant-wide.

    - None: tenant admin (the only unrestricted role)
    - []:    the user has no role, or no role resolves to a branch
    - [uuid, ...]: the branches the user may read and write

    Note the previous implementation collapsed an empty result to ``None``,
    which made *any* non-admin without a branch assignment a tenant-wide reader —
    and since only ``branch_manager`` was ever required to carry a branch, that
    included every ``cashier``, ``manager``, ``viewer`` and custom role.
    """
    if not (user and user.is_authenticated):
        return None
    cached = getattr(user, _SCOPE_CACHE_ATTR, _SCOPE_MISSING)
    if cached is not _SCOPE_MISSING:
        return cached

    if is_tenant_admin_user(user):
        result = None
    else:
        branch_ids = _role_scoped_ids(user, "branch_id")
        warehouse_branch_ids = _role_scoped_ids(
            user, "warehouse__branches", "warehouse__branches__id"
        )
        result = sorted(set(branch_ids) | set(warehouse_branch_ids), key=str)

    try:
        setattr(user, _SCOPE_CACHE_ATTR, result)
    except AttributeError:
        pass
    return result


def get_user_warehouse_scope_ids(user):
    """Return warehouse IDs the user may access, or None if unrestricted.

    The warehouse-axis twin of :func:`get_user_branch_scope_ids`, scoped by
    ``UserRole.warehouse``.

    - None: tenant admin
    - []:    no role resolves to a warehouse
    - [uuid, ...]: the warehouses the user may read and write
    """
    if not (user and user.is_authenticated):
        return None
    cached = getattr(user, _WAREHOUSE_SCOPE_CACHE_ATTR, _SCOPE_MISSING)
    if cached is not _SCOPE_MISSING:
        return cached

    if is_tenant_admin_user(user):
        result = None
    else:
        result = sorted(set(_role_scoped_ids(user, "warehouse_id")), key=str)

    try:
        setattr(user, _WAREHOUSE_SCOPE_CACHE_ATTR, result)
    except AttributeError:
        pass
    return result


def get_user_location_scope_ids(user):
    """Return the ``(branch_ids, warehouse_ids)`` pair for a stock-location user."""
    return get_user_branch_scope_ids(user), get_user_warehouse_scope_ids(user)


def get_branch_manager_scope_ids(user):
    """Deprecated alias for ``get_user_branch_scope_ids``."""
    return get_user_branch_scope_ids(user)


def _coerce_uuid(value, label: str) -> UUID:
    """Normalize a branch/warehouse identifier to a UUID.

    Accepts a model instance (callers usually have one straight out of
    ``validated_data``) as well as a raw UUID or string.
    """
    if hasattr(value, "pk"):
        value = value.pk
    if isinstance(value, UUID):
        return value
    try:
        return UUID(str(value))
    except (TypeError, ValueError) as exc:
        raise DomainAPIException(
            error_code=ErrorCode.VALIDATION_ERROR,
            user_message=f"Invalid {label} identifier.",
            status_code=400,
        ) from exc


def assert_user_branch_access(user, branch_id) -> None:
    """Raise DomainAPIException when user cannot access the given branch."""
    scope_ids = get_user_branch_scope_ids(user)
    if scope_ids is None:
        return
    branch_uuid = _coerce_uuid(branch_id, "branch")
    if not scope_ids or branch_uuid not in scope_ids:
        raise DomainAPIException(
            error_code=ErrorCode.PERMISSION_DENIED,
            user_message="You do not have access to this branch.",
            status_code=403,
        )


def assert_user_warehouse_access(user, warehouse_id) -> None:
    """Raise DomainAPIException when user cannot access the given warehouse."""
    scope_ids = get_user_warehouse_scope_ids(user)
    if scope_ids is None:
        return
    warehouse_uuid = _coerce_uuid(warehouse_id, "warehouse")
    if not scope_ids or warehouse_uuid not in scope_ids:
        raise DomainAPIException(
            error_code=ErrorCode.PERMISSION_DENIED,
            user_message="You do not have access to this warehouse.",
            status_code=403,
        )


def assert_user_location_access(user, branch_id=None, warehouse_id=None) -> None:
    """Assert the user may act on a stock location, on whichever axis it uses.

    Stock models carry ``branch`` and ``warehouse`` as mutually exclusive
    alternatives (``StockLevel.location_type``), so a location is identified by
    whichever one is populated. Passing both, or neither, is a caller bug and
    raises rather than silently passing.
    """
    if (branch_id is None) == (warehouse_id is None):
        raise DomainAPIException(
            error_code=ErrorCode.VALIDATION_ERROR,
            user_message=(
                "Exactly one of branch or warehouse must be provided for a "
                "stock location."
            ),
            status_code=400,
        )
    if branch_id is not None:
        assert_user_branch_access(user, branch_id)
        return
    assert_user_warehouse_access(user, warehouse_id)


def assert_actor_can_assign_scope(actor, *, branch=None, warehouse=None) -> None:
    """Assert the actor may grant a role scoped to the given branch/warehouse.

    ``branch`` and ``warehouse`` are both optional: an unscoped assignment is
    permitted here and tightened by the scoping-model phase, while a scoped one
    must name a location the actor can actually reach.
    """
    if not (actor and actor.is_authenticated):
        raise DomainAPIException(
            error_code=ErrorCode.PERMISSION_DENIED,
            user_message="Authentication required.",
            status_code=403,
        )
    if is_tenant_admin_user(actor):
        return
    if branch is not None:
        assert_user_branch_access(actor, branch)
    if warehouse is not None:
        assert_user_warehouse_access(actor, warehouse)


def assert_actor_can_manage_user(actor, target_user) -> None:
    """Assert ``actor`` may modify ``target_user``'s roles or status.

    Role administration is gated on ``permissions:edit``, but a branch-scoped
    role administrator could previously rewrite or deactivate a user belonging to
    a different branch, because only the *list* endpoints were branch-scoped.
    The target is reachable only if every branch it is assigned to is inside the
    actor's own scope.
    """
    if not (actor and actor.is_authenticated):
        raise DomainAPIException(
            error_code=ErrorCode.PERMISSION_DENIED,
            user_message="Authentication required.",
            status_code=403,
        )
    if is_tenant_admin_user(actor):
        return
    if is_tenant_admin_user(target_user):
        raise DomainAPIException(
            error_code=ErrorCode.PERMISSION_DENIED,
            user_message="You cannot modify a tenant administrator.",
            status_code=403,
        )
    actor_scope = get_user_branch_scope_ids(actor)
    if actor_scope is None:
        # Unrestricted non-admin: kept permissive until every non-admin role is
        # required to carry a branch. Narrowed in the scoping-model phase.
        return
    target_branches = set(
        UserRole.objects.filter(
            user_id=target_user.id, branch_id__isnull=False
        ).values_list("branch_id", flat=True)
    )
    if not target_branches or not target_branches.issubset(set(actor_scope)):
        raise DomainAPIException(
            error_code=ErrorCode.PERMISSION_DENIED,
            user_message="You do not have access to this user.",
            status_code=403,
        )


def resolve_branch_filter_id(user, branch_filter_id):
    """Return explicit branch filter or auto-select sole assigned branch."""
    if branch_filter_id not in (None, "", "all"):
        return branch_filter_id
    scope_ids = get_user_branch_scope_ids(user)
    if scope_ids and len(scope_ids) == 1:
        return str(scope_ids[0])
    return branch_filter_id


def apply_branch_scope(queryset, user, branch_field: str = "branch_id"):
    scope_ids = get_user_branch_scope_ids(user)
    if scope_ids is None:
        return queryset
    if not scope_ids:
        return queryset.none()
    return queryset.filter(**{f"{branch_field}__in": scope_ids})


def apply_branch_filter_for_tenant_admin(
    queryset,
    user,
    branch_id,
    branch_field: str = "branch_id",
):
    if not is_tenant_admin_user(user):
        return queryset
    if branch_id in (None, "", "all"):
        return queryset
    try:
        branch_id_value = branch_id
        if not isinstance(branch_id, str):
            branch_id_value = branch_id
        else:
            branch_id_value = UUID(branch_id)
    except (TypeError, ValueError):
        return queryset.none()
    return queryset.filter(**{branch_field: branch_id_value})


def scope_users_by_branch_access(queryset, user, branch_filter_id=None):
    """Filter tenant users by branch scope or optional admin branch filter."""
    scope_ids = get_user_branch_scope_ids(user)
    if scope_ids is None:
        if is_tenant_admin_user(user) and branch_filter_id not in (None, "", "all"):
            try:
                branch_uuid = UUID(str(branch_filter_id))
            except (TypeError, ValueError):
                return queryset.none()
            user_ids = UserRole.objects.filter(branch_id=branch_uuid).values_list(
                "user_id", flat=True
            )
            return queryset.filter(id__in=user_ids).distinct()
        return queryset
    if not scope_ids:
        return queryset.none()
    user_ids = UserRole.objects.filter(branch_id__in=scope_ids).values_list(
        "user_id", flat=True
    )
    return queryset.filter(id__in=user_ids).distinct()


def scope_queryset_by_branch_access(
    queryset,
    user,
    branch_field: str = "branch_id",
    branch_filter_id=None,
):
    queryset = apply_branch_scope(queryset, user, branch_field=branch_field)
    return apply_branch_filter_for_tenant_admin(
        queryset,
        user,
        branch_filter_id,
        branch_field=branch_field,
    )


def apply_warehouse_scope(queryset, user, warehouse_field: str = "warehouse_id"):
    """Restrict a queryset to the warehouses the user is scoped to."""
    scope_ids = get_user_warehouse_scope_ids(user)
    if scope_ids is None:
        return queryset
    if not scope_ids:
        return queryset.none()
    return queryset.filter(**{f"{warehouse_field}__in": scope_ids})


def apply_location_scope(
    queryset,
    user,
    branch_field: str = "branch_id",
    warehouse_field: str = "warehouse_id",
):
    """Restrict a stock-location queryset to the user's branch *or* warehouse rows.

    Stock models treat ``branch`` and ``warehouse`` as alternatives
    (``StockLevel.location_type``), so the two halves must be unioned rather than
    intersected: a branch manager must see branch rows, a warehouse manager must
    see warehouse rows, and neither may see the other's. Tenant admins — the only
    user with an unrestricted scope — see everything.
    """
    branch_ids, warehouse_ids = get_user_location_scope_ids(user)
    if branch_ids is None and warehouse_ids is None:
        return queryset
    if not branch_ids and not warehouse_ids:
        return queryset.none()

    condition = Q()
    matched = False
    if branch_ids:
        condition |= Q(**{f"{branch_field}__in": branch_ids})
        matched = True
    if warehouse_ids:
        condition |= Q(**{f"{warehouse_field}__in": warehouse_ids})
        matched = True
    if not matched:
        return queryset.none()
    return queryset.filter(condition)
