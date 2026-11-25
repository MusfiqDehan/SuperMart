"""Helpers for label generation views."""

from __future__ import annotations

from rest_framework.exceptions import PermissionDenied

from apps.access.services.permissions import user_can
from apps.inventory.models import LabelPreset


def feature_key_for_code_type(code_type: str) -> str:
    if code_type == LabelPreset.CODE_QRCODE:
        return "qrcodes"
    return "barcodes"


def ensure_label_permission(user, code_type: str, level: str = "view") -> None:
    key = feature_key_for_code_type(code_type)
    if not user_can(user, key, level):
        raise PermissionDenied(
            detail=f"You do not have permission to generate {code_type} labels."
        )


def resolve_label_preset(validated_data: dict) -> LabelPreset:
    preset_id = validated_data.get("preset_id")
    if preset_id:
        preset = LabelPreset.objects.filter(pk=preset_id).first()
        if preset is None:
            raise ValueError("preset_not_found")
        return preset

    label_size = validated_data["label_size"]
    code_type = validated_data["code_type"]
    return LabelPreset(
        name="Custom",
        code_type=code_type,
        width_mm=label_size["width_mm"],
        height_mm=label_size["height_mm"],
        symbology=label_size.get("symbology") or LabelPreset.SYMB_CODE128,
        is_system=False,
    )
