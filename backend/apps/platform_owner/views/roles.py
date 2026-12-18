"""Platform RBAC roles, permissions matrix, and modules catalog CRUD."""

from __future__ import annotations

from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework import serializers, status
from rest_framework.views import APIView

from apps.tenancy.constants import PLATFORM_MODULES
from apps.tenancy.models import (
    PlatformRole,
    PlatformRolePermission,
    PlatformUserRole,
)
from apps.tenancy.models.constants import PERMISSION_LEVEL_CHOICES
from apps.tenancy.permissions import IsPlatformFeaturePermission
from apps.tenancy.services.audit import TenantAuditService
from apps.tenancy.services.platform_permissions import PlatformPermissionService
from shared.cache.helpers import invalidate_platform_role_permissions
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode


class PlatformRoleSerializer(serializers.ModelSerializer):
    user_count = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = PlatformRole
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "is_system",
            "color",
            "user_count",
            "permissions",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "is_system", "user_count", "permissions", "created_at", "updated_at"]

    def get_user_count(self, obj) -> int:
        if hasattr(obj, "annotated_user_count"):
            return int(obj.annotated_user_count or 0)
        return obj.user_assignments.count()

    def get_permissions(self, obj) -> list[dict]:
        return [
            {
                "id": str(p.id),
                "module_key": p.module_key,
                "permission_level": p.permission_level,
            }
            for p in obj.permissions.all()
        ]


class PlatformRolePermissionInputSerializer(serializers.Serializer):
    module_key = serializers.ChoiceField(choices=[(k, k) for k in PLATFORM_MODULES])
    permission_level = serializers.ChoiceField(choices=PERMISSION_LEVEL_CHOICES)


class PlatformModulesCatalogView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.platform_users", "view")
    ]

    def get(self, request):
        cms_keys = {
            "platform.pages",
            "platform.blogs",
            "platform.locations",
            "platform.testimonials",
            "platform.faq",
        }
        admin_keys = {
            "platform.platform_users",
            "platform.features",
            "platform.audit_logs",
            "platform.settings",
            "platform.billing",
        }
        items = [
            {
                "key": key,
                "name": label,
                "group": (
                    "Content"
                    if key in cms_keys
                    else "Administration"
                    if key in admin_keys
                    else "Overview"
                ),
                "description": f"Access to {label}",
            }
            for key, label in PLATFORM_MODULES.items()
        ]
        return success_response(data={"items": items}, message="Platform modules retrieved.")


class PlatformRoleListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsPlatformFeaturePermission.require("platform.platform_users", "edit")()]
        return [IsPlatformFeaturePermission.require("platform.platform_users", "view")()]

    def get(self, request):
        with schema_context(get_public_schema_name()):
            qs = (
                PlatformRole.objects.annotate(
                    annotated_user_count=Count("user_assignments", distinct=True)
                )
                .prefetch_related("permissions")
                .order_by("name")
            )
            data = PlatformRoleSerializer(qs, many=True).data
        return success_response(data={"items": data}, message="Platform roles retrieved.")

    def post(self, request):
        serializer = PlatformRoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with schema_context(get_public_schema_name()):
            role = serializer.save(is_system=False)
        TenantAuditService.log(
            request=request,
            action="platform.role.created",
            target_type="platform_role",
            target_id=role.id,
            metadata={"slug": role.slug},
        )
        return success_response(
            data=PlatformRoleSerializer(role).data,
            message="Platform role created.",
            http_status=status.HTTP_201_CREATED,
        )


class PlatformRoleDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsPlatformFeaturePermission.require("platform.platform_users", "view")()]
        return [IsPlatformFeaturePermission.require("platform.platform_users", "edit")()]

    def get(self, request, role_id):
        with schema_context(get_public_schema_name()):
            role = get_object_or_404(
                PlatformRole.objects.prefetch_related("permissions"), pk=role_id
            )
            data = PlatformRoleSerializer(role).data
        return success_response(data=data, message="Platform role retrieved.")

    def patch(self, request, role_id):
        with schema_context(get_public_schema_name()):
            role = get_object_or_404(PlatformRole, pk=role_id)
            if role.is_system and "slug" in request.data and request.data["slug"] != role.slug:
                return error_response(
                    message="System role slugs cannot be modified.",
                    error_code=str(ErrorCode.VALIDATION_ERROR),
                    http_status=status.HTTP_400_BAD_REQUEST,
                )
            serializer = PlatformRoleSerializer(role, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            role = serializer.save()
        TenantAuditService.log(
            request=request,
            action="platform.role.updated",
            target_type="platform_role",
            target_id=role.id,
            metadata={"slug": role.slug},
        )
        return success_response(
            data=PlatformRoleSerializer(role).data,
            message="Platform role updated.",
        )

    def delete(self, request, role_id):
        with schema_context(get_public_schema_name()):
            role = get_object_or_404(PlatformRole, pk=role_id)
            if role.is_system:
                return error_response(
                    message="System roles cannot be deleted.",
                    error_code=str(ErrorCode.VALIDATION_ERROR),
                    http_status=status.HTTP_400_BAD_REQUEST,
                )
            slug = role.slug
            role.delete()
        TenantAuditService.log(
            request=request,
            action="platform.role.deleted",
            target_type="platform_role",
            target_id=role_id,
            metadata={"slug": slug},
        )
        return success_response(data={}, message="Platform role deleted.")


class PlatformRolePermissionsView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsPlatformFeaturePermission.require("platform.platform_users", "view")()]
        return [IsPlatformFeaturePermission.require("platform.platform_users", "edit")()]

    def get(self, request, role_id):
        with schema_context(get_public_schema_name()):
            role = get_object_or_404(PlatformRole, pk=role_id)
            rows = [
                {
                    "module_key": p.module_key,
                    "permission_level": p.permission_level,
                }
                for p in role.permissions.all()
            ]
        return success_response(
            data={"role_id": str(role.id), "permissions": rows},
            message="Platform role permissions retrieved.",
        )

    def put(self, request, role_id):
        raw_perms = request.data.get("permissions")
        if not isinstance(raw_perms, list):
            return error_response(
                message="permissions list is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = PlatformRolePermissionInputSerializer(data=raw_perms, many=True)
        serializer.is_valid(raise_exception=True)

        with schema_context(get_public_schema_name()):
            role = get_object_or_404(PlatformRole, pk=role_id)
            if role.slug == "superadmin":
                return error_response(
                    message="Superadmin permissions cannot be restricted.",
                    error_code=str(ErrorCode.VALIDATION_ERROR),
                    http_status=status.HTTP_400_BAD_REQUEST,
                )
            wanted = {
                entry["module_key"]: entry["permission_level"]
                for entry in serializer.validated_data
            }
            if not PlatformPermissionService.is_superadmin(request.user):
                actor_role_ids = set(
                    PlatformUserRole.objects.filter(user=request.user).values_list(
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
                actor_map = PlatformPermissionService.get_permission_map(request.user)
                for module_key, level in wanted.items():
                    if level_rank.get(level, 0) > level_rank.get(
                        actor_map.get(module_key, "none"), 0
                    ):
                        return error_response(
                            message=(
                                f"Cannot grant higher permission than you hold for "
                                f"'{module_key}'."
                            ),
                            error_code=str(ErrorCode.PERMISSION_DENIED),
                            http_status=status.HTTP_403_FORBIDDEN,
                        )
            with transaction.atomic():
                existing = {
                    p.module_key: p
                    for p in PlatformRolePermission.all_objects.filter(role=role)
                }
                for module_key, level in wanted.items():
                    row = existing.get(module_key)
                    if row is None:
                        PlatformRolePermission.objects.create(
                            role=role,
                            module_key=module_key,
                            permission_level=level,
                        )
                    else:
                        row.is_deleted = False
                        row.deleted_at = None
                        row.permission_level = level
                        row.save(
                            update_fields=[
                                "is_deleted",
                                "deleted_at",
                                "permission_level",
                                "updated_at",
                            ]
                        )
                for module_key, row in existing.items():
                    if module_key not in wanted and not row.is_deleted:
                        row.delete()
            invalidate_platform_role_permissions(role.id)

        TenantAuditService.log(
            request=request,
            action="platform.role.permissions_updated",
            target_type="platform_role",
            target_id=role_id,
            metadata={"count": len(wanted)},
        )
        return success_response(
            data={"status": "ok", "count": len(wanted)},
            message="Platform role permissions updated.",
        )
