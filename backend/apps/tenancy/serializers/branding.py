"""Tenant branding serializers."""

from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework import serializers

from apps.tenancy.models import PlatformSettings, Tenant
from apps.tenancy.services.app_releases import normalize_app_releases
from apps.tenancy.theme_colors import (
    DEFAULT_PRIMARY_COLOR,
    DEFAULT_SECONDARY_COLOR,
    normalize_hex_color,
)
from shared.services.asset_attachment import serialize_asset_summary


class TenantBrandingSerializer(serializers.ModelSerializer):
    company_logo = serializers.SerializerMethodField()
    reset_colors = serializers.BooleanField(
        write_only=True, required=False, default=False
    )
    platform_primary_color = serializers.SerializerMethodField()
    platform_secondary_color = serializers.SerializerMethodField()

    class Meta:
        model = Tenant
        fields = [
            "id",
            "name",
            "slug",
            "company_logo",
            "primary_color",
            "secondary_color",
            "uses_platform_branding",
            "platform_primary_color",
            "platform_secondary_color",
            "app_releases",
            "reset_colors",
        ]
        read_only_fields = [
            "id",
            "slug",
            "company_logo",
            "uses_platform_branding",
            "platform_primary_color",
            "platform_secondary_color",
        ]

    def _get_platform_colors(self) -> tuple[str, str]:
        cached = getattr(self, "_platform_colors", None)
        if cached is not None:
            return cached
        with schema_context(get_public_schema_name()):
            ps = PlatformSettings.objects.only("primary_color", "secondary_color").first()
        colors = (
            (ps.primary_color if ps and ps.primary_color else DEFAULT_PRIMARY_COLOR),
            (ps.secondary_color if ps and ps.secondary_color else DEFAULT_SECONDARY_COLOR),
        )
        self._platform_colors = colors
        return colors

    def get_company_logo(self, obj):
        return serialize_asset_summary(obj.get_company_logo_asset())

    def get_platform_primary_color(self, obj):
        return self._get_platform_colors()[0]

    def get_platform_secondary_color(self, obj):
        return self._get_platform_colors()[1]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        effective_primary, effective_secondary = instance.get_effective_brand_colors()
        data["primary_color"] = effective_primary
        data["secondary_color"] = effective_secondary
        return data

    def validate_name(self, value):
        cleaned = (value or "").strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError("Store name must be at least 2 characters.")
        return cleaned

    def validate_primary_color(self, value):
        try:
            return normalize_hex_color(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def validate_secondary_color(self, value):
        try:
            return normalize_hex_color(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def validate_app_releases(self, value):
        try:
            return normalize_app_releases(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def update(self, instance, validated_data):
        reset_colors = validated_data.pop("reset_colors", False)
        if reset_colors:
            plat_primary, plat_secondary = self._get_platform_colors()
            instance.uses_platform_branding = True
            instance.primary_color = plat_primary
            instance.secondary_color = plat_secondary
            validated_data.pop("primary_color", None)
            validated_data.pop("secondary_color", None)
        elif "primary_color" in validated_data or "secondary_color" in validated_data:
            instance.uses_platform_branding = False

        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        return instance
