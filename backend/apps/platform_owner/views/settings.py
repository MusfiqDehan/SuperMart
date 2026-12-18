from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from typing import Any

from apps.platform_owner.openapi import PLATFORM_OWNER_TAG, envelope_responses
from apps.platform_owner.serializers import PlatformSettingsSerializer
from apps.tenancy.models import PlatformSettings
from apps.tenancy.permissions import IsPlatformFeaturePermission
from shared.openapi import document_crud_view
from shared.views import ModelCRUDView


@document_crud_view(
    tags=[PLATFORM_OWNER_TAG],
    operations={
        "GET": {
            "summary": "Read platform settings",
            "description": (
                "Returns the PlatformSettings singleton. Creates defaults if missing. "
                "Requires platform.settings view permission."
            ),
            "responses": envelope_responses(
                (status.HTTP_200_OK, "Platform settings envelope."),
            ),
        },
        "PATCH": {
            "summary": "Update platform settings",
            "description": (
                "Partially updates the PlatformSettings singleton. Requires "
                "platform.settings edit permission."
            ),
            "request": PlatformSettingsSerializer,
            "responses": envelope_responses(
                (status.HTTP_200_OK, "Updated platform settings envelope."),
                (status.HTTP_400_BAD_REQUEST, "Validation error."),
            ),
        },
    },
)
class PlatformSettingsView(ModelCRUDView):
    http_method_names = ["get", "patch", "head", "options"]
    queryset = PlatformSettings.objects.all()
    serializer_class = PlatformSettingsSerializer
    pagination_class = None

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsPlatformFeaturePermission.require("platform.settings", "view")()]
        return [IsPlatformFeaturePermission.require("platform.settings", "edit")()]

    def get_object(self):
        return PlatformSettings.get_solo()

    def get(self, request: Request, pk: Any | None = None, **kwargs: Any) -> Response:
        return self._retrieve(None)

    def patch(self, request: Request, pk: Any | None = None, **kwargs: Any) -> Response:
        # Platform settings are a singleton served at /settings/ with no pk in the
        # URL, so `pk` must be optional here exactly as it is on get(). Requiring it
        # made every PATCH raise TypeError before reaching the handler -> a bare 500.
        response = self._update(None, request, partial=True)
        if response.status_code < 400:
            from django.core.cache import cache
            from apps.tenancy.views.public_resolve import PLATFORM_BRANDING_CACHE_KEY

            cache.delete(PLATFORM_BRANDING_CACHE_KEY)
        return response

    def get_success_message(self, action: str) -> str:
        if action == "update":
            return "Platform settings updated."
        return "Platform settings retrieved."


def _invalidate_platform_branding_cache() -> None:
    from django.core.cache import cache
    from apps.tenancy.views.public_resolve import PLATFORM_BRANDING_CACHE_KEY

    cache.delete(PLATFORM_BRANDING_CACHE_KEY)


class _PlatformSettingsAssetBaseView(ModelCRUDView):
    """Base upload/delete handler for PlatformSettings singleton brand assets."""

    role: str = "thumbnail"
    field_name: str = ""
    response_key: str = ""
    label: str = "Asset"

    def get_parsers(self):
        from rest_framework.parsers import MultiPartParser

        return [MultiPartParser()]

    def get_permissions(self):
        return [IsPlatformFeaturePermission.require("platform.settings", "edit")()]

    def put(self, request: Request, **kwargs: Any) -> Response:
        return self._upload(request)

    def patch(self, request: Request, **kwargs: Any) -> Response:
        return self._upload(request)

    def _upload(self, request: Request) -> Response:
        from shared.responses import error_response, success_response
        from shared.responses.error_codes import ErrorCode
        from shared.services.asset_attachment import (
            AssetAttachmentService,
            serialize_asset_summary,
        )

        uploaded = request.FILES.get("file")
        if not uploaded:
            return error_response(
                message="No file provided.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        ps = PlatformSettings.get_solo()
        rel = AssetAttachmentService.attach_image(
            file=uploaded,
            parent=ps,
            role=self.role,
            field_name=self.field_name,
        )
        _invalidate_platform_branding_cache()
        return success_response(
            data={self.response_key: serialize_asset_summary(rel.asset)},
            message=f"{self.label} updated.",
        )

    def delete(self, request: Request, **kwargs: Any) -> Response:
        from shared.responses import success_response
        from shared.services.asset_attachment import AssetAttachmentService

        ps = PlatformSettings.get_solo()
        AssetAttachmentService.remove_primary(
            parent=ps,
            role=self.role,
            field_name=self.field_name,
        )
        _invalidate_platform_branding_cache()
        return success_response(
            data={self.response_key: None},
            message=f"{self.label} removed.",
        )


class PlatformSettingsFaviconView(_PlatformSettingsAssetBaseView):
    role = "thumbnail"
    field_name = "platform_favicon"
    response_key = "favicon"
    label = "Platform favicon"


class PlatformSettingsSocialCoverView(_PlatformSettingsAssetBaseView):
    role = "cover"
    field_name = "platform_social_cover"
    response_key = "social_cover"
    label = "Platform social cover"
