from __future__ import annotations

from uuid import UUID

from django.db.models import Q
from django_tenants.utils import get_public_schema_name, schema_context

from apps.tenancy.models import Tenant
from apps.tenancy.services.features import patch_tenant_feature_overrides

PLATFORM_LANDING_FEATURE_KEY = "landing_page"


class TenantAdministrationService:
    @staticmethod
    def list_tenants_queryset(*, search: str = "", status: str = ""):
        with schema_context(get_public_schema_name()):
            qs = (
                Tenant.objects.exclude(schema_name=get_public_schema_name())
                .prefetch_related("domains")
                .order_by("name")
            )

            if search:
                qs = qs.filter(
                    Q(name__icontains=search)
                    | Q(owner_email__icontains=search)
                    | Q(slug__icontains=search)
                )
            if status:
                statuses = [s.strip() for s in status.split(",") if s.strip()]
                if statuses:
                    q = Q()
                    for s in statuses:
                        if s == "inactive":
                            q |= Q(is_enabled=False)
                        elif s == "suspended":
                            q |= Q(status="suspended")
                        elif s == "cancelled":
                            q |= Q(status="cancelled")
                        else:
                            q |= Q(status=s, is_enabled=True)
                    qs = qs.filter(q)
            return qs

    @staticmethod
    def get_tenant(tenant_id: UUID) -> Tenant | None:
        with schema_context(get_public_schema_name()):
            return Tenant.objects.filter(pk=tenant_id).first()

    @staticmethod
    def update_tenant(tenant_id: UUID, data: dict) -> Tenant | None:
        with schema_context(get_public_schema_name()):
            tenant = Tenant.objects.filter(pk=tenant_id).first()
            if tenant is None:
                return None
            allowed_fields = {
                "status",
                "is_enabled",
                "is_read_only",
                "max_users",
                "max_branches",
                "max_roles",
                "max_staff_per_branch",
                "plan",
                "name",
                "owner_email",
                "billing_email",
                "timezone",
                "locale",
                "currency",
                "custom_domain_enabled",
                "landing_page_enabled",
            }
            update_fields = []
            for field, value in data.items():
                if field in allowed_fields:
                    setattr(tenant, field, value)
                    update_fields.append(field)
            if update_fields:
                update_fields.append("updated_at")
                tenant.save(update_fields=update_fields)
            return tenant

    @staticmethod
    def set_tenant_read_only(tenant_id: UUID, is_read_only: bool) -> Tenant | None:
        with schema_context(get_public_schema_name()):
            tenant = Tenant.objects.filter(pk=tenant_id).first()
            if tenant is None:
                return None
            tenant.is_read_only = bool(is_read_only)
            tenant.save(update_fields=["is_read_only", "updated_at"])
            return tenant

    @staticmethod
    def get_tenant_feature_overrides(tenant_id: UUID) -> dict | None:
        tenant = Tenant.objects.filter(pk=tenant_id).first()
        if tenant is None:
            return None
        return tenant.features or {}

    @staticmethod
    def get_tenant_platform_flags(tenant_id: UUID) -> dict | None:
        tenant = Tenant.objects.filter(pk=tenant_id).first()
        if tenant is None:
            return None
        return {
            PLATFORM_LANDING_FEATURE_KEY: bool(tenant.landing_page_enabled),
        }

    @staticmethod
    def patch_tenant_feature_overrides_for_admin(
        tenant_id: UUID,
        overrides: dict,
        *,
        platform_flags: dict | None = None,
    ) -> tuple[dict, dict] | None:
        tenant = Tenant.objects.filter(pk=tenant_id).first()
        if tenant is None:
            return None

        feature_overrides = dict(overrides or {})
        if PLATFORM_LANDING_FEATURE_KEY in feature_overrides:
            tenant.landing_page_enabled = bool(
                feature_overrides.pop(PLATFORM_LANDING_FEATURE_KEY)
            )
            tenant.save(update_fields=["landing_page_enabled", "updated_at"])

        if platform_flags and PLATFORM_LANDING_FEATURE_KEY in platform_flags:
            tenant.landing_page_enabled = bool(
                platform_flags[PLATFORM_LANDING_FEATURE_KEY]
            )
            tenant.save(update_fields=["landing_page_enabled", "updated_at"])

        merged = patch_tenant_feature_overrides(tenant, feature_overrides)
        flags = {
            PLATFORM_LANDING_FEATURE_KEY: bool(tenant.landing_page_enabled),
        }
        return merged, flags

    @staticmethod
    def suspend_tenant(tenant_id: UUID) -> Tenant | None:
        with schema_context(get_public_schema_name()):
            tenant = Tenant.objects.filter(pk=tenant_id).first()
            if tenant is None:
                return None
            tenant.status = "suspended"
            tenant.is_enabled = False
            tenant.save(update_fields=["status", "is_enabled", "updated_at"])
            return tenant

    @staticmethod
    def activate_tenant(tenant_id: UUID) -> Tenant | None:
        with schema_context(get_public_schema_name()):
            tenant = Tenant.objects.filter(pk=tenant_id).first()
            if tenant is None:
                return None
            tenant.status = "active"
            tenant.is_enabled = True
            tenant.save(update_fields=["status", "is_enabled", "updated_at"])
            return tenant

    @staticmethod
    def get_tenant_counts() -> dict:
        with schema_context(get_public_schema_name()):
            public = get_public_schema_name()
            base = Tenant.objects.exclude(schema_name=public)
            return {
                "total": base.count(),
                "active": base.filter(status="active", is_enabled=True).count(),
                "trial": base.filter(status="trial", is_enabled=True).count(),
                "suspended": base.filter(status="suspended").count(),
                "cancelled": base.filter(status="cancelled").count(),
                "inactive": base.filter(
                    Q(is_enabled=False) | Q(status__in=["suspended", "cancelled"])
                ).count(),
            }
