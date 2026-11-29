from rest_framework import serializers

from apps.tenancy.models import PlatformSettings
from apps.tenancy.theme_colors import normalize_hex_color


class PlatformSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlatformSettings
        fields = [
            "id",
            "default_timezone",
            "default_language",
            "default_currency",
            "enable_custom_domains",
            "primary_color",
            "secondary_color",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_at"]

    def validate_default_timezone(self, value):
        import zoneinfo

        try:
            zoneinfo.ZoneInfo(value)
        except Exception as exc:
            raise serializers.ValidationError("Invalid IANA timezone.") from exc
        return value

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
