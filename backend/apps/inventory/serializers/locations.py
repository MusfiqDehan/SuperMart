from rest_framework import serializers

from apps.inventory.models import Supplier, Warehouse


class WarehouseSerializer(serializers.ModelSerializer):
    manager_name = serializers.SerializerMethodField()

    class Meta:
        model = Warehouse
        fields = [
            "id",
            "name",
            "code",
            "manager",
            "manager_name",
            "contact_person",
            "phone",
            "address",
            "city",
            "is_central",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "manager",
            "manager_name",
            "contact_person",
            "created_at",
            "updated_at",
        ]

    def get_manager_name(self, obj):
        if obj.manager_id and obj.manager:
            return getattr(obj.manager, "full_name", None) or obj.manager.email
        return None


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = [
            "id",
            "code",
            "name",
            "email",
            "phone",
            "address",
            "city",
            "country",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
