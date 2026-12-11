from rest_framework import serializers

from apps.tenancy.models import PlatformSettings
from apps.tenancy.theme_colors import normalize_hex_color


class PlatformSettingsSerializer(serializers.ModelSerializer):
    favicon = serializers.SerializerMethodField()
    social_cover = serializers.SerializerMethodField()

    class Meta:
        model = PlatformSettings
        fields = [
            "id",
            "default_timezone",
            "default_language",
            "default_currency",
            "enable_currency_conversion",
            "usd_to_bdt_rate",
            "exchange_rates",
            "enable_custom_domains",
            "primary_color",
            "secondary_color",
            "favicon",
            "social_cover",
            "updated_at",
        ]
        read_only_fields = ["id", "favicon", "social_cover", "updated_at"]

    def get_favicon(self, obj):
        from django.db.utils import ProgrammingError
        from shared.services.asset_attachment import serialize_asset_summary

        try:
            return serialize_asset_summary(obj.get_favicon_asset())
        except ProgrammingError:
            return None

    def get_social_cover(self, obj):
        from django.db.utils import ProgrammingError
        from shared.services.asset_attachment import serialize_asset_summary

        try:
            return serialize_asset_summary(obj.get_social_cover_asset())
        except ProgrammingError:
            return None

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
