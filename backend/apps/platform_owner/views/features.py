from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from apps.platform_owner.openapi import PLATFORM_OWNER_TAG, envelope_responses
from apps.platform_owner.serializers import PlatformFeatureSerializer
from apps.platform_owner.services import PlatformFeatureService
from apps.tenancy.feature_registry import CORE_LOCKED_FEATURE_KEYS
from apps.tenancy.permissions import IsPlatformFeaturePermission
from drf_spectacular.utils import OpenApiResponse
from shared.openapi import document_crud_view
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.views import ModelCRUDView


@document_crud_view(
    tags=[PLATFORM_OWNER_TAG],
    operations={
        "GET": {
            "summary": "List canonical platform feature registry",
            "description": (
                "Returns all canonical feature definitions synced from code. "
                "Dynamic feature creation is disabled; features are controlled via "
                "global status, subscription packages, and per-tenant overrides. "
                "Requires platform.features view permission."
            ),
            "responses": {
                status.HTTP_200_OK: OpenApiResponse(
                    description="Feature list envelope."
                ),
            },
        },
    },
)
class PlatformFeatureListCreateView(ModelCRUDView):
    """Read-only list of canonical features (dynamic creation intentionally disabled)."""

    serializer_class = PlatformFeatureSerializer
    pagination_class = None
    http_method_names = ["get", "head", "options"]
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.features", "view")
    ]

    def get_queryset(self):
        qs = PlatformFeatureService.list_features()
        scope = self.request.query_params.get("scope")
        if scope:
            qs = qs.filter(scope=scope)
        return qs

    def get(self, request: Request, *args, **kwargs) -> Response:
        features = list(self.get_queryset())
        items = PlatformFeatureService.serialize_many(features)
        return success_response(
            data={"items": items},
            message=self.get_success_message("list"),
        )

    def get_success_message(self, action: str) -> str:
        return "Features retrieved."


@document_crud_view(
    tags=[PLATFORM_OWNER_TAG],
    operations={
        "PATCH": {
            "summary": "Update canonical feature status or metadata",
            "description": (
                "Partially updates a canonical feature's global availability (is_enabled), "
                "dependencies, or default_config. Feature key and scope are immutable. "
                "Requires platform.features edit permission."
            ),
            "request": PlatformFeatureSerializer,
            "responses": envelope_responses(
                (status.HTTP_200_OK, "Feature updated."),
                (status.HTTP_400_BAD_REQUEST, "Validation error."),
                (status.HTTP_404_NOT_FOUND, "Feature not found."),
            ),
        },
    },
)
class PlatformFeatureDetailView(ModelCRUDView):
    serializer_class = PlatformFeatureSerializer
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.features", "edit")
    ]
    http_method_names = ["get", "patch", "head", "options"]
    lookup_field = "key"
    lookup_url_kwarg = "feature_key"

    def get_queryset(self):
        return PlatformFeatureService.list_features()

    def get_success_message(self, action: str) -> str:
        if action == "retrieve":
            return "Feature retrieved."
        return "Feature updated."

    def patch(self, request, feature_key, **kwargs):
        return self._update(feature_key, request, partial=True)

    def _update(self, pk, request: Request, partial: bool) -> Response:
        feature = self.get_object()
        serializer = PlatformFeatureSerializer(
            feature, data=request.data, partial=partial
        )
        serializer.is_valid(raise_exception=True)
        try:
            updated = PlatformFeatureService.update_feature(
                feature, data=dict(serializer.validated_data)
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        from apps.tenancy.models import Tenant
        from apps.tenancy.services.audit import TenantAuditService
        from django_tenants.utils import get_public_schema_name
        from shared.cache.helpers import invalidate_tenant_features

        if "is_enabled" in request.data:
            public = get_public_schema_name()
            for tid in Tenant.objects.exclude(schema_name=public).values_list(
                "id", flat=True
            ):
                invalidate_tenant_features(tid)
        TenantAuditService.log(
            request=request,
            action="platform.feature.updated",
            target_type="feature",
            target_id=updated.key,
            metadata={"fields": sorted(serializer.validated_data.keys())},
        )
        return success_response(
            data=PlatformFeatureSerializer(updated).data,
            message=self.get_success_message("update"),
        )


class PlatformFeatureBulkView(ModelCRUDView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.features", "edit")
    ]

    def post(self, request: Request, pk=None, **kwargs) -> Response:
        from apps.tenancy.models import Feature, Tenant
        from apps.tenancy.services.audit import TenantAuditService
        from django_tenants.utils import get_public_schema_name
        from shared.cache.helpers import invalidate_tenant_features

        keys = request.data.get("keys")
        is_enabled = request.data.get("is_enabled")
        if not isinstance(keys, list) or not keys or not isinstance(is_enabled, bool):
            return error_response(
                message="keys (non-empty list) and is_enabled (boolean) are required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        qs = Feature.objects.filter(key__in=keys)
        if not is_enabled:
            qs = qs.exclude(key__in=CORE_LOCKED_FEATURE_KEYS)
        updated_count = qs.update(is_enabled=is_enabled)
        public = get_public_schema_name()
        for tid in Tenant.objects.exclude(schema_name=public).values_list(
            "id", flat=True
        ):
            invalidate_tenant_features(tid)
        TenantAuditService.log(
            request=request,
            action="platform.feature.bulk_updated",
            target_type="feature",
            target_id=",".join(keys[:5]),
            metadata={"keys": keys, "is_enabled": is_enabled, "updated": updated_count},
        )
        return success_response(
            data={"updated_count": updated_count},
            message="Features updated.",
        )


class PlatformFeatureUsageView(ModelCRUDView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.features", "view")
    ]

    def get(self, request: Request, feature_key: str, **kwargs) -> Response:
        from apps.billing.models import PackageFeature
        from apps.tenancy.models import Feature, Tenant, TenantAuditLog
        from django.shortcuts import get_object_or_404
        from django_tenants.utils import get_public_schema_name

        feature = get_object_or_404(Feature, key=feature_key)
        public = get_public_schema_name()
        plans = list(
            PackageFeature.objects.filter(feature=feature)
            .select_related("package")
            .values("package__id", "package__slug", "package__name")
        )
        overrides = []
        for tenant in Tenant.objects.exclude(schema_name=public).only(
            "id", "name", "slug", "plan", "features"
        ):
            fmap = tenant.features or {}
            if feature.key in fmap:
                overrides.append(
                    {
                        "tenant_id": str(tenant.id),
                        "tenant_name": tenant.name,
                        "tenant_slug": tenant.slug,
                        "plan": tenant.plan,
                        "override": fmap[feature.key],
                    }
                )
        history = [
            {
                "id": str(log.id),
                "action": log.action,
                "actor_email": log.actor_email,
                "metadata": log.metadata,
                "created_at": log.created_at,
            }
            for log in TenantAuditLog.objects.filter(
                target_type="feature", target_id=feature.key
            ).order_by("-created_at")[:20]
        ]
        return success_response(
            data={
                "feature": PlatformFeatureSerializer(feature).data,
                "plans": [
                    {
                        "id": str(p["package__id"]),
                        "slug": p["package__slug"],
                        "name": p["package__name"],
                    }
                    for p in plans
                ],
                "tenant_overrides": overrides,
                "history": history,
            },
            message="Feature usage retrieved.",
        )
