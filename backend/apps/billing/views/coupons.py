from rest_framework import serializers

from apps.billing.models import PlatformCoupon
from apps.billing.openapi import PLATFORM_BILLING_TAG
from apps.tenancy.permissions import IsPlatformFeaturePermission
from shared.openapi import document_crud_view
from shared.views import ModelCRUDView


class PlatformCouponSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlatformCoupon
        fields = [
            "id",
            "code",
            "description",
            "discount_type",
            "discount_value",
            "max_uses",
            "used_count",
            "valid_from",
            "valid_to",
            "applicable_packages",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "used_count", "created_at", "updated_at"]


@document_crud_view(
    tags=[PLATFORM_BILLING_TAG],
    operations={
        "GET": {
            "summary": "List platform subscription coupons",
            "description": "Retrieve all platform-level subscription discount coupons.",
        },
        "POST": {
            "summary": "Create platform subscription coupon",
            "description": "Create a new platform-level subscription discount coupon.",
        },
    },
)
class PlatformCouponListCreateView(ModelCRUDView):
    queryset = PlatformCoupon.objects.all().order_by("-created_at")
    serializer_class = PlatformCouponSerializer
    pagination_class = None

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsPlatformFeaturePermission.require("platform.billing", "edit")()]
        return [IsPlatformFeaturePermission.require("platform.billing", "view")()]

    def get_success_message(self, action: str) -> str:
        return {
            "list": "Platform coupons retrieved.",
            "create": "Platform coupon created.",
            "retrieve": "Platform coupon retrieved.",
            "update": "Platform coupon updated.",
            "destroy": "Platform coupon deleted.",
        }.get(action, "Operation successful.")


class PlatformCouponDetailView(PlatformCouponListCreateView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsPlatformFeaturePermission.require("platform.billing", "view")()]
        return [IsPlatformFeaturePermission.require("platform.billing", "edit")()]
