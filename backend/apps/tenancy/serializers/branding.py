"""Tenant branding serializers."""

from rest_framework import serializers

from apps.tenancy.models import Tenant
from apps.tenancy.theme_colors import normalize_hex_color
from shared.services.asset_attachment import serialize_asset_summary


class TenantBrandingSerializer(serializers.ModelSerializer):
    company_logo = serializers.SerializerMethodField()

    class Meta:
        model = Tenant
        fields = [
            "id",
            "name",
            "slug",
            "company_logo",
            "primary_color",
            "secondary_color",
        ]
        read_only_fields = ["id", "name", "slug", "company_logo"]

    def get_company_logo(self, obj):
        return serialize_asset_summary(obj.get_company_logo_asset())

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
