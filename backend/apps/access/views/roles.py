"""API views for tenant-scoped RBAC."""

from typing import Any

from django.db import connection, transaction
from django_tenants.utils import get_public_schema_name
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.models import Role, RolePermission, UserRole
from apps.access.openapi import (
    TENANT_ACCESS_TAG,
    document_crud_view,
    envelope_responses,
)
from apps.access.permissions import IsRoleAdmin
from apps.access.serializers import (
    RolePermissionsBulkSerializer,
    RoleSerializer,
    UserRoleSerializer,
)
from apps.access.services.permissions import get_effective_permission_map
from apps.tenancy.feature_registry import (
    PACKAGE_GATED_KEYS,
    PERMISSION_KEYS,
    TENANT_REGISTRY,
)
from apps.tenancy.services import get_tenant_enabled_feature_keys
from shared.cache.helpers import (
    ACCESS_ME_TTL,
    access_me_key,
    get_cached_value,
    invalidate_role_permissions,
    invalidate_user_permissions,
)
from shared.responses import error_response, list_success_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.services.asset_attachment import serialize_asset_summary
from shared.tenancy.helpers import (
    assert_actor_can_assign_scope,
    assert_actor_can_manage_user,
    is_tenant_admin_user,
    scope_queryset_by_branch_access,
)
from shared.tenancy.limits import (
    custom_role_capacity_exceeded,
    role_assignment_capacity_exceeded,
)
from shared.views import ModelCRUDView


@document_crud_view(
    tags=[TENANT_ACCESS_TAG],
    operations={
        "GET": {
            "summary": "List tenant roles",
            "description": (
                "Lists custom and system roles in the current tenant. Requires role "
                "administrator permission."
            ),
        },
        "POST": {
            "summary": "Create tenant role",
            "description": (
                "Creates a custom tenant role when capacity allows. Requires role "
                "administrator permission."
            ),
        },
    },
)
class RoleListCreateView(ModelCRUDView):
    queryset = (
        Role.objects.all()
        .prefetch_related("permissions", "user_assignments")
        .order_by("name")
    )
    serializer_class = RoleSerializer
    permission_classes = [IsRoleAdmin]
    pagination_class = None

    def _create(self, request):
        limit_error = custom_role_capacity_exceeded()
        if limit_error is not None:
            return error_response(
                message=limit_error["detail"],
                error_code=limit_error.get("code", str(ErrorCode.PERMISSION_DENIED)),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        return super()._create(request)

    def get_success_message(self, action: str) -> str:
        return {
            "list": "Roles retrieved successfully.",
            "create": "Role created successfully.",
        }.get(action, "Operation successful.")


@document_crud_view(
    tags=[TENANT_ACCESS_TAG],
    operations={
        "GET": {
            "summary": "Retrieve tenant role",
            "description": (
                "Returns a single role by ID. Requires role administrator permission."
            ),
        },
        "PUT": {
            "summary": "Replace tenant role",
            "description": (
                "Replaces a role by ID. Requires role administrator permission."
            ),
        },
        "PATCH": {
            "summary": "Update tenant role",
            "description": (
                "Partially updates a role by ID. Requires role administrator permission."
            ),
        },
        "DELETE": {
            "summary": "Delete tenant role",
            "description": (
                "Deletes a non-system role by ID. Requires role administrator "
                "permission."
            ),
        },
    },
)
class RoleDetailView(ModelCRUDView):
    queryset = Role.objects.all().prefetch_related("permissions")
    serializer_class = RoleSerializer
    permission_classes = [IsRoleAdmin]
    pagination_class = None

    def _update(self, pk, request, partial=False):
        instance = self.get_object()
        if instance.is_system:
            if not is_tenant_admin_user(request.user):
                return error_response(
                    message="Only tenant admins can modify system roles.",
                    error_code=str(ErrorCode.PERMISSION_DENIED),
                    http_status=status.HTTP_403_FORBIDDEN,
                )
            new_slug = request.data.get("slug")
            if new_slug is not None and str(new_slug).strip() != instance.slug:
                return error_response(
                    message="System role slugs cannot be renamed.",
                    error_code=str(ErrorCode.VALIDATION_ERROR),
                    http_status=status.HTTP_400_BAD_REQUEST,
                )
        return super()._update(pk, request, partial=partial)

    def delete(self, request, pk, **kwargs):
        instance = self.get_object()
        if instance.is_system:
            return error_response(
                message="System roles cannot be deleted.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        role_id = instance.id
        instance.delete()
        invalidate_role_permissions(connection.schema_name, role_id)
        return success_response(
            data={}, message="Role deleted.", http_status=status.HTTP_200_OK
        )


@extend_schema(
    methods=["GET"],
    tags=[TENANT_ACCESS_TAG],
    summary="List permissions for a role",
    description=(
        "Returns feature permission levels assigned to a role. Requires role "
        "administrator permission."
    ),
    responses=envelope_responses(
        (status.HTTP_200_OK, "Role permissions envelope."),
        (status.HTTP_404_NOT_FOUND, "Role not found."),
    ),
)
@extend_schema(
    methods=["PUT"],
    tags=[TENANT_ACCESS_TAG],
    summary="Replace permissions for a role",
    description=(
        "Replaces the full permission set for a role. Requires role administrator "
        "permission."
    ),
    request=RolePermissionsBulkSerializer,
    responses=envelope_responses(
        (status.HTTP_200_OK, "Permissions updated envelope."),
        (status.HTTP_400_BAD_REQUEST, "Validation error."),
        (status.HTTP_404_NOT_FOUND, "Role not found."),
    ),
)
class RolePermissionsView(APIView):
    permission_classes = [IsRoleAdmin]

    def get(self, request, role_id):
        role = generics.get_object_or_404(Role, pk=role_id)
        return success_response(
            data={
                "role_id": str(role.id),
                "permissions": list(
                    role.permissions.values("feature_key", "permission_level")
                ),
            },
            message="Role permissions retrieved.",
        )

    def put(self, request, role_id):
        role = generics.get_object_or_404(Role, pk=role_id)
        serializer = RolePermissionsBulkSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not is_tenant_admin_user(request.user):
            if role.is_system:
                return error_response(
                    message="Only tenant admins can modify system role permissions.",
                    error_code=str(ErrorCode.PERMISSION_DENIED),
                    http_status=status.HTTP_403_FORBIDDEN,
                )
            actor_role_ids = set(
                UserRole.objects.filter(user_id=request.user.id).values_list(
                    "role_id", flat=True
                )
            )
            if role.id in actor_role_ids:
                return error_response(
                    message="You cannot modify permissions for your own role.",
                    error_code=str(ErrorCode.PERMISSION_DENIED),
                    http_status=status.HTTP_403_FORBIDDEN,
                )
            level_rank = {"none": 0, "view": 1, "edit": 2, "full": 3}
            actor_map = get_effective_permission_map(request.user)
            for entry in serializer.validated_data["permissions"]:
                key = entry["feature_key"]
                wanted_rank = level_rank.get(entry["permission_level"], 0)
                actor_rank = level_rank.get(actor_map.get(key, "none"), 0)
                if wanted_rank > actor_rank:
                    return error_response(
                        message=f"Cannot grant higher permission than you hold for '{key}'.",
                        error_code=str(ErrorCode.PERMISSION_DENIED),
                        http_status=status.HTTP_403_FORBIDDEN,
                    )
        with transaction.atomic():
            existing = {p.feature_key: p for p in role.permissions.all()}
            sent_keys = set()
            for entry in serializer.validated_data["permissions"]:
                key = entry["feature_key"]
                level = entry["permission_level"]
                sent_keys.add(key)
                if key in existing:
                    perm = existing[key]
                    if perm.permission_level != level:
                        perm.permission_level = level
                        perm.save(update_fields=["permission_level"])
                else:
                    RolePermission.objects.create(
                        role=role, feature_key=key, permission_level=level
                    )
            for key, perm in existing.items():
                if key not in sent_keys:
                    perm.delete()
        invalidate_role_permissions(connection.schema_name, role.id)
        return success_response(data={"status": "ok"}, message="Permissions updated.")


@document_crud_view(
    tags=[TENANT_ACCESS_TAG],
    operations={
        "GET": {
            "summary": "List user role assignments",
            "description": (
                "Lists user-to-role assignments scoped by branch access. Supports an "
                "optional branch query filter. Requires role administrator permission."
            ),
        },
        "POST": {
            "summary": "Create user role assignment",
            "description": (
                "Assigns a role to a user when capacity allows. Requires role "
                "administrator permission."
            ),
        },
    },
)
class UserRoleListCreateView(ModelCRUDView):
    queryset = (
        UserRole.objects.select_related("role", "branch", "warehouse")
        .all()
        .order_by("id")
    )
    serializer_class = UserRoleSerializer
    permission_classes = [IsRoleAdmin]
    pagination_class = None

    def get_queryset(self):
        queryset = super().get_queryset()
        return scope_queryset_by_branch_access(
            queryset,
            self.request.user,
            branch_field="branch_id",
            branch_filter_id=self.request.query_params.get("branch"),
        )

    def _create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        role = serializer.validated_data.get("role")
        if role is not None:
            if role.slug == "admin" and not is_tenant_admin_user(request.user):
                return error_response(
                    message="Only tenant admins can assign the admin role.",
                    error_code=str(ErrorCode.PERMISSION_DENIED),
                    http_status=status.HTTP_403_FORBIDDEN,
                )
            limit_error = role_assignment_capacity_exceeded(role.slug)
            if limit_error is not None:
                return error_response(
                    message=limit_error["detail"],
                    error_code=limit_error.get(
                        "code", str(ErrorCode.PERMISSION_DENIED)
                    ),
                    http_status=status.HTTP_403_FORBIDDEN,
                )
        target_user_id = serializer.validated_data.get("user_id")
        if target_user_id is not None and not is_tenant_admin_user(request.user):
            from apps.tenancy.models import User

            target_user = User.objects.filter(pk=target_user_id).first()
            if target_user is not None:
                assert_actor_can_manage_user(request.user, target_user)
        # get_queryset() only scopes reads, so a branch-scoped role admin could
        # otherwise create an assignment pinned to a branch they cannot access.
        assert_actor_can_assign_scope(
            request.user,
            branch=serializer.validated_data.get("branch"),
            warehouse=serializer.validated_data.get("warehouse"),
        )
        actor_email = getattr(request.user, "email", "") or ""
        instance = serializer.save(assigned_by_email=actor_email)
        invalidate_user_permissions(connection.schema_name, instance.user_id)
        return success_response(
            data=self.get_serializer(instance).data,
            message=self.get_success_message("create"),
            http_status=status.HTTP_201_CREATED,
        )


@document_crud_view(
    tags=[TENANT_ACCESS_TAG],
    operations={
        "GET": {
            "summary": "Retrieve user role assignment",
            "description": (
                "Returns a single user role assignment by ID. Requires role administrator "
                "permission."
            ),
        },
        "PUT": {
            "summary": "Replace user role assignment",
            "description": (
                "Replaces a user role assignment by ID. Requires role administrator "
                "permission."
            ),
        },
        "PATCH": {
            "summary": "Update user role assignment",
            "description": (
                "Partially updates a user role assignment by ID. Requires role "
                "administrator permission."
            ),
        },
        "DELETE": {
            "summary": "Delete user role assignment",
            "description": (
                "Removes a user role assignment by ID. Requires role administrator "
                "permission."
            ),
        },
    },
)
class UserRoleDetailView(ModelCRUDView):
    queryset = UserRole.objects.select_related("role", "branch", "warehouse").all()
    serializer_class = UserRoleSerializer
    permission_classes = [IsRoleAdmin]
    pagination_class = None

    def get_queryset(self):
        queryset = super().get_queryset()
        return scope_queryset_by_branch_access(
            queryset,
            self.request.user,
            branch_field="branch_id",
            branch_filter_id=self.request.query_params.get("branch"),
        )

    def _update(self, pk, request, partial=False):
        instance = self.get_object()
        if instance.role.slug == "admin" and not is_tenant_admin_user(request.user):
            return error_response(
                message="Only tenant admins can modify admin role assignments.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        new_role = serializer.validated_data.get("role", instance.role)
        if new_role is not None and new_role.slug == "admin" and not is_tenant_admin_user(request.user):
            return error_response(
                message="Only tenant admins can assign the admin role.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        new_branch = serializer.validated_data.get("branch", instance.branch)
        new_warehouse = serializer.validated_data.get("warehouse", instance.warehouse)
        assert_actor_can_assign_scope(
            request.user, branch=new_branch, warehouse=new_warehouse
        )
        updated = serializer.save()
        invalidate_user_permissions(connection.schema_name, instance.user_id)
        if updated.user_id != instance.user_id:
            invalidate_user_permissions(connection.schema_name, updated.user_id)
        return success_response(
            data=self.get_serializer(updated).data,
            message=self.get_success_message("update"),
        )

    def delete(self, request, pk, **kwargs):
        instance = self.get_object()
        if instance.role.slug == "admin" and not is_tenant_admin_user(request.user):
            return error_response(
                message="Only tenant admins can remove admin role assignments.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        user_id = instance.user_id
        instance.delete()
        invalidate_user_permissions(connection.schema_name, user_id)
        return success_response(data={}, message="User role removed.")


@extend_schema(
    tags=[TENANT_ACCESS_TAG],
    summary="Get current user permissions",
    description=(
        "Returns the authenticated user's effective permission map, assigned roles, and "
        "enabled tenant features. Responses may be cached per tenant user."
    ),
    responses=envelope_responses(
        (status.HTTP_200_OK, "Current user permissions envelope."),
    ),
)
class MyPermissionsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        user = request.user
        schema_name = connection.schema_name

        def build_payload() -> dict[str, Any]:
            tenant = getattr(request, "tenant", None) or getattr(user, "tenant", None)
            # Resolves the tenant-admin bypass into the map, so clients that gate
            # on `permissions.<key>` alone (e.g. the desktop POS) do not lock the
            # tenant owner out of every screen.
            permission_map = get_effective_permission_map(user, tenant)
            role_slugs = list(
                UserRole.objects.filter(user_id=user.id)
                .select_related("role")
                .values_list("role__slug", flat=True)
                .distinct()
            )
            feature_keys: list[str] = []
            if tenant is not None and schema_name != get_public_schema_name():
                feature_keys = sorted(get_tenant_enabled_feature_keys(tenant))
            return {
                "user_id": str(user.id),
                "email": user.email,
                "full_name": getattr(user, "full_name", "") or "",
                "profile_picture": serialize_asset_summary(
                    user.get_profile_picture_asset()
                ),
                "role_slugs": role_slugs,
                "is_tenant_admin": is_tenant_admin_user(user),
                "permissions": permission_map,
                "enabled_features": feature_keys,
                # Keys whose access the billing package gates BEFORE the
                # tenant-admin bypass in user_can(). Clients need this to hide
                # menus/routes an admin would otherwise open and then 403 on.
                "package_gated_features": sorted(PACKAGE_GATED_KEYS),
            }

        if schema_name == get_public_schema_name():
            data = build_payload()
            data["is_read_only"] = False
            return success_response(
                data=data, message="Permissions retrieved."
            )

        payload = dict(
            get_cached_value(
                access_me_key(schema_name, user.id),
                ACCESS_ME_TTL,
                build_payload,
            )
        )
        # Always overlay live tenant read-only flag so toggling Read-Only in Platform Admin
        # takes effect immediately without waiting for ACCESS_ME_TTL cache expiry.
        req_tenant = getattr(request, "tenant", None)
        payload["is_read_only"] = bool(getattr(req_tenant, "is_read_only", False))
        return success_response(data=payload, message="Permissions retrieved.")


@extend_schema(
    tags=[TENANT_ACCESS_TAG],
    summary="List tenant feature catalog",
    description=(
        "Returns the tenant feature catalog used when configuring role permissions. "
        "Only keys the API actually enforces are listed, so a granted permission "
        "always corresponds to real access. Requires role administrator permission."
    ),
    responses=envelope_responses(
        (status.HTTP_200_OK, "Feature catalog list envelope."),
    ),
)
class TenantFeatureCatalogView(APIView):
    permission_classes = [IsRoleAdmin]

    def get(self, request: Request) -> Response:
        items: list[dict[str, Any]] = []
        seen: set[str] = set()
        for group in TENANT_REGISTRY:
            group_label = group.get("group", "")
            for item in group.get("children", []):
                key = item["key"]
                # Only advertise keys a permission class checks. Listing the rest
                # let admins grant e.g. "Brands: view" that no endpoint honours,
                # so the UI showed access the API then denied.
                if key not in PERMISSION_KEYS:
                    continue
                if key in seen:
                    continue
                seen.add(key)
                items.append(
                    {
                        "key": key,
                        "name": item["name"],
                        "group": group_label,
                        "parent_key": None,
                        "description": "",
                    }
                )
        return list_success_response(items=items, message="Feature catalog retrieved.")
