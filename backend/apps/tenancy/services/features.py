from __future__ import annotations

from apps.tenancy.models import Tenant
from shared.cache.helpers import (
    TENANT_FEATURE_TTL,
    get_cached_value,
    invalidate_tenant_features,
    tenant_feature_key,
)


def _load_tenant_enabled_feature_keys(tenant: Tenant) -> set[str]:
    from apps.billing.services.features import resolve_tenant_feature_keys

    return resolve_tenant_feature_keys(tenant)


def get_tenant_enabled_feature_keys(tenant: Tenant) -> set[str]:
    """Return enabled feature keys for a tenant (cached)."""
    return get_cached_value(
        tenant_feature_key(tenant.id),
        TENANT_FEATURE_TTL,
        lambda: _load_tenant_enabled_feature_keys(tenant),
    )


def tenant_has_feature(tenant, feature_key: str) -> bool:
    """Check whether a tenant currently has access to a given feature."""
    if tenant is None:
        return False
    return feature_key in get_tenant_enabled_feature_keys(tenant)


def set_tenant_features(tenant: Tenant, feature_keys: set[str] | list[str]) -> None:
    """Replace tenant.features with the given enabled keys (legacy/simple form)."""
    tenant.features = {key: True for key in feature_keys}
    tenant.save(update_fields=["features", "updated_at"])
    invalidate_tenant_features(tenant.id)


def patch_tenant_feature_overrides(tenant: Tenant, overrides: dict) -> dict:
    """Merge platform admin feature overrides into tenant.features.

    - Passing ``None`` for a key removes the override (tenant inherits from its package).
    - Passing ``True`` / ``False`` or ``{"enabled": bool, "force_enable": bool}`` sets
      the per-tenant override.
    - Unknown feature keys outside the canonical registry are rejected.
    """
    from django_tenants.utils import get_public_schema_name, schema_context
    from apps.tenancy.feature_registry import default_feature_keys
    from apps.tenancy.models import Feature

    allowed_keys = set(default_feature_keys())
    with schema_context(get_public_schema_name()):
        allowed_keys.update(Feature.objects.values_list("key", flat=True))

    unknown = [k for k in overrides.keys() if k not in allowed_keys]
    if unknown:
        raise ValueError(
            f"Unknown feature key(s): {', '.join(sorted(unknown))}. "
            "Only canonical platform features can be toggled."
        )

    current = dict(tenant.features) if isinstance(tenant.features, dict) else {}
    for key, value in overrides.items():
        if value is None:
            current.pop(key, None)
        else:
            current[key] = value
    tenant.features = current
    tenant.save(update_fields=["features", "updated_at"])
    invalidate_tenant_features(tenant.id)
    return current
