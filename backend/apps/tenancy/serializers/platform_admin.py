from django.db.utils import DatabaseError
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework import serializers

from apps.access.models import UserRole
from apps.tenancy.models import Tenant, User


class TenantListSerializer(serializers.ModelSerializer):
    domains = serializers.SerializerMethodField()
    admins = serializers.SerializerMethodField()
    admin_name = serializers.SerializerMethodField()
    admin_email = serializers.SerializerMethodField()
    logo_url = serializers.SerializerMethodField()

    class Meta:
        model = Tenant
        fields = [
            "id",
            "name",
            "schema_name",
            "slug",
            "code",
            "owner_email",
            "billing_email",
            "plan",
            "status",
            "is_enabled",
            "is_read_only",
            "timezone",
            "locale",
            "currency",
            "custom_domain_enabled",
            "landing_page_enabled",
            "max_users",
            "max_branches",
            "max_roles",
            "max_staff_per_branch",
            "created_at",
            "domains",
            "admins",
            "admin_name",
            "admin_email",
            "logo_url",
        ]
        read_only_fields = fields

    def get_domains(self, obj):
        # Honors prefetch_related("domains") instead of issuing N+1 values_list queries.
        return [d.domain for d in obj.domains.all()]

    def get_admins(self, obj):
        if obj.schema_name == get_public_schema_name():
            return []
        admins_cache = getattr(self, "_admins_cache", None)
        if admins_cache is None:
            admins_cache = {}
            self._admins_cache = admins_cache
        key = str(obj.id)
        if key in admins_cache:
            return admins_cache[key]
        try:
            with schema_context(obj.schema_name):
                admin_ids = UserRole.objects.filter(role__slug="admin").values_list(
                    "user_id", flat=True
                )
                admins = User.objects.filter(id__in=admin_ids).order_by("email", "id")
                result = [
                    {
                        "id": str(u.id),
                        "email": u.email,
                        "full_name": u.full_name,
                        "is_active": u.is_active,
                    }
                    for u in admins
                ]
        except DatabaseError:
            result = []
        admins_cache[key] = result
        return result

    def _get_primary_admin(self, obj):
        admins = self.get_admins(obj)
        return admins[0] if admins else None

    def get_admin_name(self, obj):
        admin = self._get_primary_admin(obj)
        return admin["full_name"] if admin else None

    def get_admin_email(self, obj):
        admin = self._get_primary_admin(obj)
        return admin["email"] if admin else obj.owner_email

    def get_logo_url(self, obj):
        asset = obj.get_company_logo_asset()
        if asset and hasattr(asset, "file") and asset.file:
            return asset.file.url
        return None


class TenantUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = [
            "name",
            "owner_email",
            "billing_email",
            "plan",
            "status",
            "is_enabled",
            "is_read_only",
            "timezone",
            "locale",
            "currency",
            "custom_domain_enabled",
            "landing_page_enabled",
            "max_users",
            "max_branches",
            "max_roles",
            "max_staff_per_branch",
            "features",
            "metadata",
        ]
