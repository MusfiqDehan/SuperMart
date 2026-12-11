from __future__ import annotations

from apps.tenancy.feature_registry import (
    CORE_LOCKED_FEATURE_KEYS,
    PACKAGE_GATED_KEYS,
    TENANT_REGISTRY_BY_KEY,
)
from apps.tenancy.models import Feature


class PlatformFeatureService:
    @staticmethod
    def list_features():
        return (
            Feature.objects.all().select_related("parent").order_by("sort_order", "key")
        )

    @staticmethod
    def update_feature(feature: Feature, *, data: dict) -> Feature:
        blocked = {"key", "scope", "is_system"}
        if blocked.intersection(data.keys()):
            raise ValueError(
                "Cannot change key, scope, or is_system on canonical registry features."
            )
        if data.get("is_enabled") is False and feature.key in CORE_LOCKED_FEATURE_KEYS:
            raise ValueError(
                f"Core feature '{feature.key}' cannot be globally disabled."
            )
        parent_key = data.pop("parent_key", None)
        if parent_key is not None:
            if parent_key == "":
                feature.parent = None
            else:
                parent = Feature.objects.filter(key=parent_key).first()
                if parent is None:
                    raise ValueError("Parent feature not found.")
                feature.parent = parent
        for field, value in data.items():
            setattr(feature, field, value)
        feature.save()
        return feature

    @staticmethod
    def _build_serialization_context() -> tuple[dict[str, list[dict]], dict[str, int]]:
        from collections import defaultdict
        from apps.billing.models import PackageFeature
        from apps.tenancy.models import Tenant
        from django_tenants.utils import get_public_schema_name

        plans_by_feature: dict[str, list[dict]] = defaultdict(list)
        seen_pairs: set[tuple[str, str]] = set()
        for row in (
            PackageFeature.objects.select_related("package", "feature")
            .values("feature_id", "package__id", "package__slug", "package__name")
        ):
            fid = str(row["feature_id"])
            pid = str(row["package__id"])
            if (fid, pid) in seen_pairs:
                continue
            seen_pairs.add((fid, pid))
            plans_by_feature[fid].append(
                {
                    "id": pid,
                    "slug": row["package__slug"],
                    "name": row["package__name"],
                }
            )

        public = get_public_schema_name()
        override_counts: dict[str, int] = defaultdict(int)
        for feat_map in (
            Tenant.objects.exclude(schema_name=public).values_list(
                "features", flat=True
            )
        ):
            if isinstance(feat_map, dict):
                for k in feat_map.keys():
                    override_counts[k] += 1

        return plans_by_feature, override_counts

    @classmethod
    def _serialize_with_context(
        cls,
        feature: Feature,
        plans_by_feature: dict[str, list[dict]],
        override_counts: dict[str, int],
    ) -> dict:
        plans = plans_by_feature.get(str(feature.id), [])
        plan_slugs = sorted({row["slug"] for row in plans})
        meta = TENANT_REGISTRY_BY_KEY.get(feature.key) or {}
        category = meta.get("group") or feature.description or feature.scope.title()
        return {
            "id": str(feature.id),
            "key": feature.key,
            "name": feature.name,
            "description": feature.description,
            "category": category,
            "parent_key": feature.parent.key if feature.parent_id else None,
            "scope": feature.scope,
            "is_system": feature.is_system,
            "is_core_locked": feature.key in CORE_LOCKED_FEATURE_KEYS,
            "is_package_gated": feature.key in PACKAGE_GATED_KEYS,
            "is_enabled": bool(feature.is_enabled),
            "dependencies": feature.dependencies or [],
            "default_config": feature.default_config or {},
            "plans": plans,
            "plan_slugs": plan_slugs,
            "override_count": override_counts.get(feature.key, 0),
            "sort_order": feature.sort_order,
            "updated_at": feature.updated_at,
        }

    @classmethod
    def serialize_many(cls, features) -> list[dict]:
        plans_by_feature, override_counts = cls._build_serialization_context()
        return [
            cls._serialize_with_context(f, plans_by_feature, override_counts)
            for f in features
        ]

    @classmethod
    def serialize(cls, feature: Feature) -> dict:
        plans_by_feature, override_counts = cls._build_serialization_context()
        return cls._serialize_with_context(feature, plans_by_feature, override_counts)
