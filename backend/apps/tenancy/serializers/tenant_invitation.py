from django.utils import timezone
from rest_framework import serializers

from apps.tenancy.models import Invitation


class TenantInvitationCreateSerializer(serializers.Serializer):
    company_name = serializers.CharField(max_length=255)
    owner_email = serializers.EmailField()
    subdomain = serializers.SlugField(max_length=63)
    plan = serializers.CharField(max_length=50, default="essential")
    max_users = serializers.IntegerField(min_value=1, default=10)
    max_branches = serializers.IntegerField(min_value=1, default=1)
    max_roles = serializers.IntegerField(min_value=1, default=5)
    feature_keys = serializers.ListField(
        child=serializers.CharField(max_length=100),
        required=False,
        allow_empty=True,
    )

    def validate(self, attrs):
        attrs["owner_email"] = attrs["owner_email"].strip().lower()
        attrs["subdomain"] = attrs["subdomain"].strip().lower()
        return attrs


class TenantInvitationListSerializer(serializers.ModelSerializer):
    plan = serializers.SerializerMethodField()
    max_users = serializers.SerializerMethodField()
    max_branches = serializers.SerializerMethodField()
    max_roles = serializers.SerializerMethodField()
    feature_keys = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    invited_by = serializers.CharField(source="invited_by_email")

    class Meta:
        model = Invitation
        fields = [
            "id",
            "company_name",
            "email",
            "subdomain",
            "plan",
            "max_users",
            "max_branches",
            "max_roles",
            "feature_keys",
            "status",
            "created_at",
            "expires_at",
            "invited_by",
        ]

    def get_plan(self, obj):
        return (obj.metadata or {}).get("plan", "essential")

    def get_max_users(self, obj):
        return (obj.metadata or {}).get("max_users", 10)

    def get_max_branches(self, obj):
        return (obj.metadata or {}).get("max_branches", 1)

    def get_max_roles(self, obj):
        return (obj.metadata or {}).get("max_roles", 5)

    def get_feature_keys(self, obj):
        return (obj.metadata or {}).get("feature_keys", [])

    def get_status(self, obj):
        if obj.used_at is not None:
            metadata = obj.metadata or {}
            if metadata.get("revoked"):
                return "revoked"
            return "accepted"
        if obj.expires_at and obj.expires_at <= timezone.now():
            return "expired"
        return "pending"


class TenantInvitationTokenSerializer(serializers.Serializer):
    token = serializers.CharField()


class TenantInvitationAcceptSerializer(serializers.Serializer):
    token = serializers.CharField()
    password = serializers.CharField(write_only=True, min_length=8)
