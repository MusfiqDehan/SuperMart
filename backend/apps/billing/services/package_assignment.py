"""Assign a billing package to a tenant and sync entitlements."""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, schema_context

from apps.billing.models import Package, TenantProductSubscription
from apps.billing.services.limits_sync import (
    ACTIVE_STATUSES,
    compute_effective_limits,
    sync_tenant_denormalized_limits,
)
from apps.tenancy.feature_registry import default_feature_keys
from apps.tenancy.models import Tenant
from apps.tenancy.services.features import set_tenant_features
from shared.cache.helpers import invalidate_tenant_features


def resolve_package_feature_keys(package: Package) -> list[str]:
    if package.feature_policy == "all":
        return default_feature_keys()
    return [pf.feature.key for pf in package.package_features.select_related("feature")]


@transaction.atomic
def assign_package_to_tenant(
    tenant: Tenant,
    package: Package,
    *,
    billing_cycle: str = TenantProductSubscription.BILLING_MONTHLY,
    status: str = TenantProductSubscription.STATUS_TRIAL,
    preserve_overrides: bool = True,
) -> TenantProductSubscription:
    public = get_public_schema_name()
    with schema_context(public):
        live = Tenant.objects.select_for_update().get(pk=tenant.pk)
        existing = list(
            TenantProductSubscription.objects.select_for_update().filter(
                tenant=live,
                software_product=package.software_product,
                status__in=ACTIVE_STATUSES,
            )
        )
        now = timezone.now()
        subscription = None
        for sub in existing:
            if sub.package_id == package.id:
                subscription = sub
            else:
                sub.status = TenantProductSubscription.STATUS_CANCELLED
                sub.cancelled_at = now
                sub.save(update_fields=["status", "cancelled_at", "updated_at"])
        if subscription is None:
            subscription = TenantProductSubscription.objects.create(
                tenant=live,
                software_product=package.software_product,
                package=package,
                status=status,
                billing_cycle=billing_cycle,
                current_period_start=now,
                is_published=True,
            )
        else:
            subscription.status = status
            subscription.billing_cycle = billing_cycle
            subscription.save(update_fields=["status", "billing_cycle", "updated_at"])

        live.plan = package.slug
        live.max_users = package.max_users or live.max_users
        live.max_branches = package.max_branches or live.max_branches
        live.save(update_fields=["plan", "max_users", "max_branches", "updated_at"])
        sync_tenant_denormalized_limits(live)

        keys = set(resolve_package_feature_keys(package))
        if preserve_overrides:
            current = live.features if isinstance(live.features, dict) else {}
            for key, raw in current.items():
                if isinstance(raw, dict) and raw.get("force_enable"):
                    keys.add(key)
                elif raw is False or (isinstance(raw, dict) and raw.get("enabled") is False):
                    keys.discard(key)
        set_tenant_features(live, keys)
        invalidate_tenant_features(live.id)
        tenant.plan = live.plan
        tenant.features = live.features
        return subscription
