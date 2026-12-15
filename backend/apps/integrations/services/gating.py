"""5-layer hierarchy gating & Platform access governance for third-party plugins."""

from __future__ import annotations

from typing import Any

from django.db import transaction
from django_tenants.utils import get_public_schema_name, schema_context

from apps.billing.models import Package, PackageFeature, TenantProductSubscription
from apps.billing.services.features import _parse_override_entry, resolve_tenant_feature_keys
from apps.integrations.models import PlatformIntegrationConfig, TenantIntegrationConfig
from apps.integrations.registry import (
    META_CHILD_SLUGS,
    PLUGIN_DEFINITIONS,
    SLUG_BKASH_MERCHANT,
    SLUG_BKASH_PERSONAL,
    SLUG_FACEBOOK_PAGE,
    SLUG_GMAIL_SMTP,
    SLUG_GOOGLE_OAUTH,
    SLUG_INSTAGRAM,
    SLUG_META_OAUTH,
    SLUG_META_SUITE,
    SLUG_PATHAO,
    SLUG_SSLCOMMERZ,
    SLUG_STEADFAST,
    SLUG_THREADS,
    SLUG_WHATSAPP,
    PluginDefinition,
    get_plugin_definition,
)
from apps.tenancy.models import Feature, Tenant
from apps.tenancy.services.audit import TenantAuditService
from apps.tenancy.services.features import (
    get_tenant_enabled_feature_keys,
    patch_tenant_feature_overrides,
    tenant_has_feature,
)
from shared.cache.helpers import invalidate_tenant_features


def is_plugin_entitled_for_tenant(tenant: Tenant | None, slug: str) -> bool:
    """Return True iff Layers 1-3 grant `integrations`, parent suite (if any), and `integration_<slug>`."""
    if tenant is None:
        return False
    plugin = get_plugin_definition(slug)
    if plugin is None:
        return False
    enabled = get_tenant_enabled_feature_keys(tenant)
    if "integrations" not in enabled or plugin.feature_key not in enabled:
        return False
    if plugin.parent_feature_key and plugin.parent_feature_key not in enabled:
        return False
    return True


def get_entitled_plugins_for_tenant(tenant: Tenant | None) -> list[PluginDefinition]:
    """Return strictly the plugins entitled to this tenant (fail-closed)."""
    if tenant is None:
        return []
    enabled = get_tenant_enabled_feature_keys(tenant)
    if "integrations" not in enabled:
        return []
    result: list[PluginDefinition] = []
    for plugin in PLUGIN_DEFINITIONS:
        if not plugin.supports_tenant_config:
            continue
        if plugin.feature_key not in enabled:
            continue
        if plugin.parent_feature_key and plugin.parent_feature_key not in enabled:
            continue
        result.append(plugin)
    return result


def get_platform_config(slug: str) -> PlatformIntegrationConfig | None:
    with schema_context(get_public_schema_name()):
        return PlatformIntegrationConfig.objects.filter(slug=slug).first()


def get_tenant_config(slug: str) -> TenantIntegrationConfig | None:
    return TenantIntegrationConfig.objects.filter(slug=slug).first()


def resolve_meta_app_credentials(channel_slug: str = SLUG_META_SUITE) -> dict[str, Any]:
    """Resolve effective Platform Meta App credentials for a Meta channel or Meta OAuth.

    Child plugins (and `meta_oauth`) inherit `meta_suite` credentials by default when
    `use_shared_meta_app` is True, or use their own Platform override when False.
    """
    with schema_context(get_public_schema_name()):
        suite_cfg = PlatformIntegrationConfig.objects.filter(slug=SLUG_META_SUITE).first()
        suite_pub = (suite_cfg.public_config or {}) if suite_cfg else {}
        suite_sec = suite_cfg.get_secrets() if suite_cfg else {}

        chan_cfg = (
            PlatformIntegrationConfig.objects.filter(slug=channel_slug).first()
            if channel_slug != SLUG_META_SUITE
            else None
        )
        chan_pub = (chan_cfg.public_config or {}) if chan_cfg else {}
        chan_sec = chan_cfg.get_secrets() if chan_cfg else {}

        use_shared = True if channel_slug == SLUG_META_SUITE else bool(
            chan_pub.get("use_shared_meta_app", True)
        )

        if use_shared:
            app_id = str(suite_pub.get("app_id") or "").strip()
            app_secret = str(suite_sec.get("app_secret") or "").strip()
            threads_app_id = str(suite_pub.get("threads_app_id") or "").strip()
            threads_app_secret = str(suite_sec.get("threads_app_secret") or "").strip()
            verify_token = str(suite_sec.get("webhook_verify_token") or "").strip()
            is_enabled = bool(
                (suite_cfg.is_enabled if suite_cfg else False)
                if channel_slug == SLUG_META_SUITE
                else (
                    (chan_cfg.is_enabled if chan_cfg else True)
                    and (suite_cfg.is_enabled if suite_cfg else False)
                )
            )
        else:
            app_id = str(chan_pub.get("app_id") or "").strip()
            app_secret = str(chan_sec.get("app_secret") or "").strip()
            threads_app_id = str(chan_pub.get("threads_app_id") or "").strip()
            threads_app_secret = str(chan_sec.get("threads_app_secret") or "").strip()
            verify_token = str(
                chan_sec.get("webhook_verify_token")
                or suite_sec.get("webhook_verify_token")
                or ""
            ).strip()
            is_enabled = bool(chan_cfg.is_enabled if chan_cfg else False)

        return {
            "is_enabled": is_enabled,
            "use_shared_meta_app": use_shared,
            "app_id": app_id,
            "app_secret": app_secret,
            "threads_app_id": threads_app_id,
            "threads_app_secret": threads_app_secret,
            "webhook_verify_token": verify_token,
            "graph_api_version": str(suite_pub.get("graph_api_version") or "v21.0").strip()
            or "v21.0",
            "whatsapp_config_id": str(suite_pub.get("whatsapp_config_id") or "").strip(),
        }


def _config_has_required_credentials(
    plugin: PluginDefinition,
    config: TenantIntegrationConfig | PlatformIntegrationConfig | None,
    *,
    is_platform: bool = False,
) -> bool:
    if config is None or not config.is_enabled:
        return False
    pub = config.public_config if isinstance(config.public_config, dict) else {}
    sec = config.get_secrets()
    if plugin.slug == SLUG_GOOGLE_OAUTH and not is_platform:
        use_platform = pub.get("use_platform_credentials", True)
        if use_platform:
            platform_cfg = get_platform_config(SLUG_GOOGLE_OAUTH)
            return _config_has_required_credentials(plugin, platform_cfg, is_platform=True)
        return bool(str(pub.get("client_id", "")).strip() and sec.get("client_secret"))
    if plugin.slug == SLUG_META_OAUTH:
        if is_platform:
            creds = resolve_meta_app_credentials(SLUG_META_OAUTH)
            return bool(creds["app_id"] and creds["app_secret"])
        use_platform = pub.get("use_platform_credentials", True)
        if use_platform:
            creds = resolve_meta_app_credentials(SLUG_META_OAUTH)
            return bool(creds["is_enabled"] and creds["app_id"] and creds["app_secret"])
        return bool(str(pub.get("app_id", "")).strip() and sec.get("app_secret"))
    if plugin.slug in META_CHILD_SLUGS and is_platform:
        creds = resolve_meta_app_credentials(plugin.slug)
        if plugin.slug == SLUG_THREADS:
            return bool(creds["threads_app_id"] and creds["threads_app_secret"])
        return bool(creds["app_id"] and creds["app_secret"])
    fields = plugin.platform_fields if is_platform else plugin.tenant_fields
    for f in fields:
        if not f.required:
            continue
        val = sec.get(f.key) if f.secret else pub.get(f.key)
        if val is None or str(val).strip() == "":
            return False
    return True


def is_plugin_runtime_ready(
    tenant: Tenant | None, slug: str
) -> tuple[bool, TenantIntegrationConfig | None]:
    """Check Layers 1-3 (entitlement) + Layer 5 (tenant config active & credentials valid)."""
    if not is_plugin_entitled_for_tenant(tenant, slug):
        return False, None
    plugin = get_plugin_definition(slug)
    if plugin is None or tenant is None:
        return False, None
    with schema_context(tenant.schema_name):
        config = get_tenant_config(slug)
    if not _config_has_required_credentials(plugin, config, is_platform=False):
        return False, config
    return True, config


def is_platform_plugin_ready(slug: str) -> tuple[bool, PlatformIntegrationConfig | None]:
    plugin = get_plugin_definition(slug)
    if plugin is None or not plugin.supports_platform_config:
        return False, None
    config = get_platform_config(slug)
    if not _config_has_required_credentials(plugin, config, is_platform=True):
        return False, config
    return True, config


def _invalidate_all_tenant_feature_caches() -> None:
    with schema_context(get_public_schema_name()):
        for tid in Tenant.objects.values_list("id", flat=True):
            invalidate_tenant_features(tid)


def serialize_platform_config(
    plugin: PluginDefinition,
    cfg: PlatformIntegrationConfig | None,
    *,
    webhook_url: str = "",
) -> dict[str, Any]:
    qr_asset = None
    if plugin.supports_qr_upload and cfg is not None:
        from shared.services.asset_attachment import serialize_asset_summary

        try:
            qr_asset = serialize_asset_summary(cfg.get_qr_image_asset())
        except Exception:
            qr_asset = None

    if cfg is None:
        defaults = {
            f.key: f.default
            for f in plugin.platform_fields
            if not f.secret and f.default is not None
        }
        return {
            "is_enabled": False,
            "is_sandbox": True,
            "public_config": defaults,
            "configured_secret_fields": [],
            "masked_secrets": {},
            "is_configured": False,
            "qr_image": qr_asset,
            "webhook_url": webhook_url,
            "last_tested_at": None,
            "last_test_status": "",
            "last_test_message": "",
        }
    return {
        "is_enabled": cfg.is_enabled,
        "is_sandbox": cfg.is_sandbox,
        "public_config": cfg.public_config or {},
        "configured_secret_fields": cfg.get_configured_secret_keys(),
        "masked_secrets": cfg.get_masked_secrets(),
        "is_configured": _config_has_required_credentials(plugin, cfg, is_platform=True),
        "qr_image": qr_asset,
        "webhook_url": webhook_url,
        "last_tested_at": cfg.last_tested_at.isoformat() if cfg.last_tested_at else None,
        "last_test_status": cfg.last_test_status,
        "last_test_message": cfg.last_test_message,
    }


def serialize_tenant_config(
    plugin: PluginDefinition,
    cfg: TenantIntegrationConfig | None,
    *,
    webhook_url: str = "",
    callback_url: str = "",
) -> dict[str, Any]:
    qr_asset = None
    if plugin.supports_qr_upload and cfg is not None:
        from shared.services.asset_attachment import serialize_asset_summary

        try:
            qr_asset = serialize_asset_summary(cfg.get_qr_image_asset())
        except Exception:
            qr_asset = None

    if cfg is None:
        defaults = {
            f.key: f.default
            for f in plugin.tenant_fields
            if not f.secret and f.default is not None
        }
        return {
            "is_enabled": False,
            "is_sandbox": True,
            "public_config": defaults,
            "configured_secret_fields": [],
            "masked_secrets": {},
            "is_configured": False,
            "qr_image": qr_asset,
            "webhook_url": webhook_url,
            "callback_url": callback_url,
            "last_tested_at": None,
            "last_test_status": "",
            "last_test_message": "",
        }
    return {
        "is_enabled": cfg.is_enabled,
        "is_sandbox": cfg.is_sandbox,
        "public_config": cfg.public_config or {},
        "configured_secret_fields": cfg.get_configured_secret_keys(),
        "masked_secrets": cfg.get_masked_secrets(),
        "is_configured": _config_has_required_credentials(plugin, cfg, is_platform=False),
        "qr_image": qr_asset,
        "webhook_url": webhook_url,
        "callback_url": callback_url,
        "last_tested_at": cfg.last_tested_at.isoformat() if cfg.last_tested_at else None,
        "last_test_status": cfg.last_test_status,
        "last_test_message": cfg.last_test_message,
    }


def get_platform_plugin_list() -> list[dict[str, Any]]:
    """Aggregate global toggle, package assignments, tenant adoption count & platform config."""
    with schema_context(get_public_schema_name()):
        feature_map = {
            f.key: f
            for f in Feature.objects.filter(
                key__in=["integrations", *(p.feature_key for p in PLUGIN_DEFINITIONS)]
            )
        }
        platform_configs = {
            c.slug: c for c in PlatformIntegrationConfig.objects.all()
        }
        packages = list(
            Package.objects.filter(is_active=True)
            .prefetch_related("package_features__feature")
            .order_by("sort_order", "name")
        )
        pkg_feature_sets: dict[str, set[str]] = {
            str(pkg.id): {
                pf.feature.key for pf in pkg.package_features.all() if not pf.is_deleted
            }
            for pkg in packages
        }
        tenants = list(Tenant.objects.exclude(schema_name="public").only("id", "schema_name", "features", "plan"))
        total_tenants = len(tenants)

        # Resolve enabled keys per tenant once
        tenant_enabled_sets: dict[str, set[str]] = {}
        for tenant in tenants:
            try:
                tenant_enabled_sets[str(tenant.id)] = resolve_tenant_feature_keys(tenant)
            except Exception:
                tenant_enabled_sets[str(tenant.id)] = set()

        hub_feature = feature_map.get("integrations")
        hub_globally_enabled = bool(hub_feature.is_enabled) if hub_feature else True

        items: list[dict[str, Any]] = []
        for plugin in PLUGIN_DEFINITIONS:
            feat = feature_map.get(plugin.feature_key)
            global_enabled = bool(feat.is_enabled) if feat else True
            entitled_package_slugs = [
                pkg.slug
                for pkg in packages
                if plugin.feature_key in pkg_feature_sets.get(str(pkg.id), set())
            ]
            enabled_tenant_count = sum(
                1
                for keys in tenant_enabled_sets.values()
                if "integrations" in keys
                and plugin.feature_key in keys
                and (not plugin.parent_feature_key or plugin.parent_feature_key in keys)
            )
            override_count = sum(
                1
                for t in tenants
                if isinstance(t.features, dict) and plugin.feature_key in t.features
            )
            items.append(
                {
                    **plugin.to_metadata_dict(),
                    "hub_globally_enabled": hub_globally_enabled,
                    "global_enabled": global_enabled,
                    "entitled_packages": entitled_package_slugs,
                    "enabled_tenant_count": enabled_tenant_count,
                    "total_tenant_count": total_tenants,
                    "override_count": override_count,
                    "platform_config": (
                        serialize_platform_config(plugin, platform_configs.get(plugin.slug))
                        if plugin.supports_platform_config
                        else None
                    ),
                }
            )
        return items


def get_platform_plugin_detail(
    slug: str, *, tenant_search: str = ""
) -> dict[str, Any] | None:
    plugin = get_plugin_definition(slug)
    if plugin is None:
        return None
    with schema_context(get_public_schema_name()):
        feat = Feature.objects.filter(key=plugin.feature_key).first()
        hub_feat = Feature.objects.filter(key="integrations").first()
        cfg = PlatformIntegrationConfig.objects.filter(slug=slug).first()

        packages = list(
            Package.objects.filter(is_active=True)
            .prefetch_related("package_features__feature")
            .order_by("sort_order", "name")
        )
        package_rows = []
        for pkg in packages:
            pkeys = {
                pf.feature.key for pf in pkg.package_features.all() if not pf.is_deleted
            }
            package_rows.append(
                {
                    "id": str(pkg.id),
                    "slug": pkg.slug,
                    "name": pkg.name,
                    "included": plugin.feature_key in pkeys,
                    "hub_included": "integrations" in pkeys,
                }
            )

        tenant_qs = Tenant.objects.exclude(schema_name="public").order_by("name")
        if tenant_search:
            from django.db.models import Q

            tenant_qs = tenant_qs.filter(
                Q(name__icontains=tenant_search)
                | Q(slug__icontains=tenant_search)
                | Q(schema_name__icontains=tenant_search)
            )
        tenants = list(tenant_qs[:100])
        sub_map = {
            sub.tenant_id: sub.package.name
            for sub in TenantProductSubscription.objects.filter(
                tenant__in=tenants
            ).select_related("package")
        }

        tenant_rows = []
        for tenant in tenants:
            overrides = tenant.features if isinstance(tenant.features, dict) else {}
            raw_override = overrides.get(plugin.feature_key)
            override_state = "inherit"
            if raw_override is not None:
                enabled_val, force_val = _parse_override_entry(raw_override)
                if force_val or enabled_val is True:
                    override_state = "enable"
                elif enabled_val is False:
                    override_state = "disable"
            effective_keys = resolve_tenant_feature_keys(tenant)
            effective_enabled = (
                "integrations" in effective_keys
                and plugin.feature_key in effective_keys
                and (not plugin.parent_feature_key or plugin.parent_feature_key in effective_keys)
            )
            tenant_rows.append(
                {
                    "id": str(tenant.id),
                    "name": tenant.name,
                    "slug": tenant.slug,
                    "status": tenant.status,
                    "plan_name": sub_map.get(tenant.id) or tenant.plan or "—",
                    "override": override_state,
                    "effective_enabled": effective_enabled,
                }
            )

        return {
            **plugin.to_metadata_dict(),
            "hub_globally_enabled": bool(hub_feat.is_enabled) if hub_feat else True,
            "global_enabled": bool(feat.is_enabled) if feat else True,
            "packages": package_rows,
            "tenants": tenant_rows,
            "platform_config": (
                serialize_platform_config(plugin, cfg)
                if plugin.supports_platform_config
                else None
            ),
        }


@transaction.atomic
def update_platform_plugin_access(
    *,
    slug: str,
    request=None,
    global_enabled: bool | None = None,
    package_ids: list[str] | None = None,
    tenant_overrides: dict[str, str | bool | None] | None = None,
    cascade_children: bool = False,
) -> dict[str, Any]:
    """Update global availability, package entitlements, and/or per-tenant overrides."""
    plugin = get_plugin_definition(slug)
    if plugin is None:
        raise ValueError(f"Unknown plugin '{slug}'.")

    target_plugins = [plugin]
    if cascade_children and slug == SLUG_META_SUITE:
        for child_slug in META_CHILD_SLUGS:
            cdef = get_plugin_definition(child_slug)
            if cdef is not None:
                target_plugins.append(cdef)

    audit_changes: dict[str, Any] = {
        "slug": slug,
        "feature_key": plugin.feature_key,
        "cascade_children": bool(cascade_children),
    }
    invalidate_all = False

    with schema_context(get_public_schema_name()):
        hub_feat, _ = Feature.objects.get_or_create(
            key="integrations",
            defaults={
                "name": "Integrations Hub",
                "description": "Integrations",
                "is_system": True,
                "scope": "tenant",
            },
        )
        suite_feat = None
        if plugin.parent_feature_key:
            suite_feat, _ = Feature.objects.get_or_create(
                key=plugin.parent_feature_key,
                defaults={
                    "name": "Meta Business Suite (All Channels)",
                    "description": "Integrations",
                    "is_system": True,
                    "scope": "tenant",
                },
            )

        target_feats: list[Feature] = []
        for tp in target_plugins:
            f_obj, _ = Feature.objects.get_or_create(
                key=tp.feature_key,
                defaults={
                    "name": tp.name,
                    "description": "Integrations",
                    "is_system": True,
                    "scope": "tenant",
                },
            )
            target_feats.append(f_obj)

        if global_enabled is not None:
            for f_obj in target_feats:
                f_obj.is_enabled = bool(global_enabled)
                f_obj.save(update_fields=["is_enabled", "updated_at"])
            # Ensure hub parent (and parent suite if any) is enabled when turning on globally
            if global_enabled and not hub_feat.is_enabled:
                hub_feat.is_enabled = True
                hub_feat.save(update_fields=["is_enabled", "updated_at"])
            if global_enabled and suite_feat is not None and not suite_feat.is_enabled:
                suite_feat.is_enabled = True
                suite_feat.save(update_fields=["is_enabled", "updated_at"])
            audit_changes["global_enabled"] = bool(global_enabled)
            invalidate_all = True

        if package_ids is not None:
            wanted = {str(pid) for pid in package_ids}
            for pkg in Package.objects.filter(is_active=True):
                pid_str = str(pkg.id)
                for f_obj in target_feats:
                    existing_pf = PackageFeature.all_objects.filter(
                        package=pkg, feature=f_obj
                    ).first()
                    if pid_str in wanted:
                        if existing_pf is None:
                            PackageFeature.objects.create(package=pkg, feature=f_obj)
                        elif existing_pf.is_deleted:
                            existing_pf.restore()
                        # Ensure parent `integrations` & parent suite (if any) are attached
                        for parent_f in (hub_feat, suite_feat):
                            if parent_f is None:
                                continue
                            pf = PackageFeature.all_objects.filter(
                                package=pkg, feature=parent_f
                            ).first()
                            if pf is None:
                                PackageFeature.objects.create(package=pkg, feature=parent_f)
                            elif pf.is_deleted:
                                pf.restore()
                    else:
                        if existing_pf is not None and not existing_pf.is_deleted:
                            existing_pf.delete()
            audit_changes["package_ids"] = sorted(wanted)
            invalidate_all = True

        if tenant_overrides:
            override_summary: dict[str, Any] = {}
            for tenant_id, mode in tenant_overrides.items():
                tenant = Tenant.objects.filter(id=tenant_id).first()
                if tenant is None:
                    continue
                patch_map: dict[str, bool | None] = {}
                if mode in (None, "inherit", ""):
                    for tp in target_plugins:
                        patch_map[tp.feature_key] = None
                    override_summary[str(tenant.id)] = "inherit"
                elif mode in (True, "enable", "true"):
                    patch_map["integrations"] = True
                    if plugin.parent_feature_key:
                        patch_map[plugin.parent_feature_key] = True
                    for tp in target_plugins:
                        patch_map[tp.feature_key] = True
                    override_summary[str(tenant.id)] = "enable"
                elif mode in (False, "disable", "false"):
                    for tp in target_plugins:
                        patch_map[tp.feature_key] = False
                    override_summary[str(tenant.id)] = "disable"
                if patch_map:
                    patch_tenant_feature_overrides(tenant, patch_map)
            audit_changes["tenant_overrides"] = override_summary

        if invalidate_all:
            _invalidate_all_tenant_feature_caches()

        TenantAuditService.log(
            action="platform.integration.access_updated",
            request=request,
            target_type="integration",
            target_id=slug,
            metadata=audit_changes,
        )

    return get_platform_plugin_detail(slug) or {}
