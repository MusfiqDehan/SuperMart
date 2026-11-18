"""DRF permission classes for tenant-scoped RBAC."""

from rest_framework.permissions import BasePermission

from apps.access.models import UserRole
from apps.access.services.permissions import get_user_permission_level, user_can
from shared.tenancy.helpers import is_tenant_admin_user
from apps.tenancy.models import PERMISSION_HIERARCHY

TENANCY_MANAGE_BRANDING = "tenancy.manage_branding"


class CanViewTenantUsers(BasePermission):
    """Tenant admins, permissions viewers, and branch managers may list users."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if is_tenant_admin_user(user):
            return True
        level = get_user_permission_level(user, "permissions")
        if PERMISSION_HIERARCHY.get(level, 0) >= PERMISSION_HIERARCHY.get("view", 0):
            return True
        return UserRole.objects.filter(
            user_id=user.id, role__slug="branch_manager"
        ).exists()


class CanManageEmployeeInvitations(BasePermission):
    """Tenant role admins and branch managers may manage employee invitations."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if IsRoleAdmin().has_permission(request, view):
            return True
        return UserRole.objects.filter(
            user_id=user.id, role__slug="branch_manager"
        ).exists()


class HasFeaturePermission(BasePermission):
    """Factory permission: requires (feature_key, required_level) on current tenant."""

    feature_key = ""
    required_level = "view"

    @classmethod
    def require(cls, feature_key: str, level: str = "view"):
        if level not in PERMISSION_HIERARCHY:
            raise ValueError(f"Invalid permission level: {level}")

        class _Bound(cls):  # type: ignore[misc,valid-type]
            pass

        _Bound.feature_key = feature_key
        _Bound.required_level = level
        _Bound.__name__ = f"HasFeature_{feature_key}_{level}"
        return _Bound

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        return user_can(user, self.feature_key, self.required_level)


class HasAnyFeaturePermission(BasePermission):
    """Require view (or other level) on at least one of the given feature keys."""

    feature_keys: tuple[str, ...] = ()
    required_level = "view"

    @classmethod
    def require(cls, *feature_keys: str, level: str = "view"):
        if level not in PERMISSION_HIERARCHY:
            raise ValueError(f"Invalid permission level: {level}")
        if not feature_keys:
            raise ValueError("At least one feature_key is required")

        class _Bound(cls):  # type: ignore[misc,valid-type]
            pass

        _Bound.feature_keys = feature_keys
        _Bound.required_level = level
        _Bound.__name__ = f"HasAnyFeature_{'_'.join(feature_keys)}_{level}"
        return _Bound

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        return any(
            user_can(user, key, self.required_level) for key in self.feature_keys
        )


class IsRoleAdmin(BasePermission):
    """Allow tenant admins or users with permissions feature edit-level."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if is_tenant_admin_user(user):
            return True
        actual = get_user_permission_level(user, "permissions")
        return PERMISSION_HIERARCHY.get(actual, 0) >= PERMISSION_HIERARCHY.get(
            "edit", 0
        )


class CanManageTenantBranding(BasePermission):
    """Allow tenant admins or users with general_settings edit-level."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if is_tenant_admin_user(user):
            return True
        # "settings" is not a registry key, so this check could never pass for a
        # non-admin: no role could ever hold a level on it.
        actual = get_user_permission_level(user, "general_settings")
        return PERMISSION_HIERARCHY.get(actual, 0) >= PERMISSION_HIERARCHY.get(
            "edit", 0
        )
