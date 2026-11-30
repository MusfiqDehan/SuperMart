"""Serializers for tenant landing page settings and public payload."""

from __future__ import annotations

from urllib.parse import urlparse

from rest_framework import serializers

from apps.tenancy.services.landing import (
    DEFAULT_LANDING_PAGE,
    MAX_FEATURE_HIGHLIGHTS,
    MAX_FOOTER_LINKS,
    TenantLandingService,
    package_landing_customizable,
)


class LandingCtaSerializer(serializers.Serializer):
    label = serializers.CharField(max_length=80)
    url = serializers.CharField(max_length=500)

    def validate_url(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("URL is required.")
        if value.startswith("/"):
            return value
        parsed = urlparse(value)
        if parsed.scheme not in ("http", "https", "mailto") or not parsed.netloc:
            if parsed.scheme == "mailto":
                return value
            raise serializers.ValidationError("URL must be relative or http(s)/mailto.")
        return value


class LandingHighlightSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=120)
    description = serializers.CharField(max_length=500, allow_blank=True)


class LandingFooterLinkSerializer(serializers.Serializer):
    label = serializers.CharField(max_length=80)
    url = serializers.CharField(max_length=500)

    def validate_url(self, value: str) -> str:
        return LandingCtaSerializer().validate_url(value)


class TenantLandingPageSerializer(serializers.Serializer):
    headline = serializers.CharField(max_length=200, allow_blank=True)
    description = serializers.CharField(max_length=2000, allow_blank=True)
    primary_cta = LandingCtaSerializer()
    secondary_cta = LandingCtaSerializer(required=False, allow_null=True)
    feature_highlights = LandingHighlightSerializer(many=True, required=False)
    social_links = serializers.DictField(
        child=serializers.CharField(max_length=500, allow_blank=True),
        required=False,
    )
    footer_links = LandingFooterLinkSerializer(many=True, required=False)

    def validate_feature_highlights(self, value):
        if len(value) > MAX_FEATURE_HIGHLIGHTS:
            raise serializers.ValidationError(
                f"At most {MAX_FEATURE_HIGHLIGHTS} highlights allowed."
            )
        return value

    def validate_footer_links(self, value):
        if len(value) > MAX_FOOTER_LINKS:
            raise serializers.ValidationError(
                f"At most {MAX_FOOTER_LINKS} footer links allowed."
            )
        return value

    def validate_social_links(self, value):
        allowed = {"facebook", "instagram", "twitter", "linkedin", "youtube", "tiktok"}
        cleaned: dict[str, str] = {}
        for key, url in value.items():
            if key not in allowed:
                raise serializers.ValidationError(f"Unsupported social link: {key}")
            url = (url or "").strip()
            if url:
                cleaned[key] = LandingCtaSerializer().validate_url(url)
        return cleaned


class TenantLandingSettingsSerializer(serializers.Serializer):
    landing_page_enabled = serializers.BooleanField(read_only=True)
    landing_page = TenantLandingPageSerializer()
    hero_image = serializers.SerializerMethodField()

    def get_hero_image(self, tenant):
        from shared.services.asset_attachment import serialize_asset_summary

        return serialize_asset_summary(tenant.get_landing_hero_asset())

    def to_representation(self, tenant):
        return {
            "landing_page_enabled": bool(tenant.landing_page_enabled),
            "landing_customizable": package_landing_customizable(tenant),
            "landing_page": TenantLandingService.get_landing_page_metadata(tenant),
            "hero_image": self.get_hero_image(tenant),
        }

    def update(self, tenant, validated_data):
        landing_page = validated_data.get("landing_page")
        if landing_page is None:
            landing_page = DEFAULT_LANDING_PAGE
        TenantLandingService.set_landing_page_metadata(tenant, landing_page)
        return self.to_representation(tenant)
