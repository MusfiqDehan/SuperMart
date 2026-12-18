"""Attach and resolve primary image assets via AssetRelation."""

from __future__ import annotations

from contextlib import AbstractContextManager, nullcontext
from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django_tenants.utils import get_public_schema_name, schema_context

from shared.models import (
    Asset,
    AssetRelation,
    AssetRelationRole,
    AssetType,
    infer_asset_type,
)

USER_PROFILE_PICTURE_ROLE = AssetRelationRole.AVATAR
USER_PROFILE_PICTURE_FIELD = "profile_picture"
TENANT_COMPANY_LOGO_ROLE = AssetRelationRole.PRIMARY_IMAGE
TENANT_COMPANY_LOGO_FIELD = "company_logo"
TENANT_LANDING_HERO_ROLE = AssetRelationRole.COVER
TENANT_LANDING_HERO_FIELD = "landing_hero"
MAX_IMAGE_UPLOAD_BYTES = 5 * 1024 * 1024


class AssetAttachmentError(ValidationError):
    """Raised when an uploaded file cannot be attached."""


def serialize_asset_summary(asset: Asset | None) -> dict[str, str] | None:
    if asset is None or asset.is_deleted:
        return None
    return {
        "id": str(asset.id),
        "url": asset.file.url if asset.file else "",
        "mime_type": asset.mime_type,
        "original_filename": asset.original_filename,
        "alt_text": asset.alt_text,
    }


class AssetAttachmentService:
    @staticmethod
    def _schema_context_for(parent: Any) -> AbstractContextManager[Any]:
        from apps.tenancy.models import Tenant

        if isinstance(parent, Tenant):
            return schema_context(get_public_schema_name())
        return nullcontext()

    _ALLOWED_PIL_FORMATS: dict[str, tuple[str, str]] = {
        "PNG": (".png", "image/png"),
        "JPEG": (".jpg", "image/jpeg"),
        "WEBP": (".webp", "image/webp"),
        "GIF": (".gif", "image/gif"),
    }

    @staticmethod
    def _validate_image_file(uploaded_file: Any) -> tuple[str, str]:
        mime_type = getattr(uploaded_file, "content_type", "") or ""
        if infer_asset_type(mime_type) != AssetType.IMAGE:
            raise AssetAttachmentError("File must be an image.")
        if mime_type.lower() in ("image/svg+xml", "image/svg"):
            # SVG can carry active content (scripts); never accept it as an
            # image upload regardless of extension sniffing.
            raise AssetAttachmentError("SVG images are not allowed.")
        size = getattr(uploaded_file, "size", 0) or 0
        if size > MAX_IMAGE_UPLOAD_BYTES:
            raise AssetAttachmentError("Image exceeds maximum upload size.")

        # Re-decode with Pillow: the client-supplied Content-Type and filename
        # extension are trivially spoofed, so derive both canonical extension
        # and MIME type strictly from Pillow's detected raster format.
        uploaded_file.seek(0)
        try:
            from PIL import Image

            img = Image.open(uploaded_file)
            detected_format = (img.format or "").upper()
            img.verify()
        except Exception as exc:
            raise AssetAttachmentError(
                "File is not a valid image."
            ) from exc
        finally:
            uploaded_file.seek(0)

        canonical = AssetAttachmentService._ALLOWED_PIL_FORMATS.get(detected_format)
        if canonical is None:
            raise AssetAttachmentError("Unsupported image format.")
        ext, canonical_mime = canonical
        # Rewrite the uploaded filename extension to the canonical raster suffix
        # so storage never preserves client-supplied .html/.svg extensions.
        orig_name = getattr(uploaded_file, "name", "upload") or "upload"
        stem = orig_name.rsplit("/", 1)[-1].rsplit("\\", 1)[-1].rsplit(".", 1)[0] or "upload"
        uploaded_file.name = f"{stem}{ext}"
        return ext, canonical_mime

    @staticmethod
    def get_primary_asset(*, parent: Any, role: str, field_name: str) -> Asset | None:
        with AssetAttachmentService._schema_context_for(parent):
            content_type = ContentType.objects.get_for_model(parent)
            relation = (
                AssetRelation.objects.filter(
                    content_type=content_type,
                    object_id=parent.pk,
                    role=role,
                    field_name=field_name,
                    is_primary=True,
                    is_deleted=False,
                )
                .select_related("asset")
                .first()
            )
            if relation is None or relation.asset.is_deleted:
                return None
            return relation.asset

    @staticmethod
    def upload_standalone_image(*, file: Any, actor: Any | None = None) -> Asset:
        """Persist an uploaded image as an Asset without an AssetRelation parent."""
        original_filename = getattr(file, "name", "upload")
        _, canonical_mime = AssetAttachmentService._validate_image_file(file)
        asset = Asset(
            file=file,
            original_filename=original_filename,
            mime_type=canonical_mime,
            file_size=getattr(file, "size", 0) or 0,
            asset_type=AssetType.IMAGE,
        )
        asset.save()
        return asset

    @staticmethod
    def attach_image(
        *,
        file: Any,
        parent: Any,
        role: str,
        field_name: str,
        actor: Any | None = None,
    ) -> AssetRelation:
        original_filename = getattr(file, "name", "upload")
        _, canonical_mime = AssetAttachmentService._validate_image_file(file)

        with AssetAttachmentService._schema_context_for(parent):
            asset = Asset(
                file=file,
                original_filename=original_filename,
                mime_type=canonical_mime,
                file_size=getattr(file, "size", 0) or 0,
                asset_type=AssetType.IMAGE,
            )
            asset.save()

            content_type = ContentType.objects.get_for_model(parent)
            relation = AssetRelation(
                asset=asset,
                content_type=content_type,
                object_id=parent.pk,
                role=role,
                field_name=field_name,
                is_primary=True,
            )
            relation.save()
            return relation

    @staticmethod
    def remove_primary(
        *,
        parent: Any,
        role: str,
        field_name: str,
        actor: Any | None = None,
    ) -> None:
        with AssetAttachmentService._schema_context_for(parent):
            content_type = ContentType.objects.get_for_model(parent)
            relations = AssetRelation.objects.filter(
                content_type=content_type,
                object_id=parent.pk,
                role=role,
                field_name=field_name,
                is_primary=True,
                is_deleted=False,
            )
            for relation in relations:
                relation.delete()
