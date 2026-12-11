"""Platform audit logs, subscriptions management, and contact inquiries APIs."""

from __future__ import annotations

from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework import serializers, status
from rest_framework.views import APIView

from apps.billing.models import Package, TenantProductSubscription
from apps.billing.services.limits_sync import sync_tenant_denormalized_limits
from apps.billing.services.subscription_billing import _sync_tenant_features_from_subscriptions
from apps.tenancy.models import ContactInquiry, Tenant, TenantAuditLog
from apps.tenancy.permissions import IsPlatformFeaturePermission
from apps.tenancy.services.audit import TenantAuditService
from shared.pagination import CursorPagination
from shared.responses import error_response, list_success_response, success_response
from shared.responses.error_codes import ErrorCode


class AuditLogSerializer(serializers.ModelSerializer):
    tenant_id = serializers.UUIDField(read_only=True)
    tenant_name = serializers.CharField(source="tenant.name", read_only=True, default="")
    tenant_slug = serializers.CharField(source="tenant.slug", read_only=True, default="")

    class Meta:
        model = TenantAuditLog
        fields = [
            "id",
            "tenant_id",
            "tenant_name",
            "tenant_slug",
            "actor_email",
            "actor_id",
            "action",
            "target_type",
            "target_id",
            "ip_address",
            "user_agent",
            "metadata",
            "created_at",
        ]


class PlatformAuditLogListView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.audit_logs", "view")
    ]

    def get(self, request):
        with schema_context(get_public_schema_name()):
            qs = TenantAuditLog.objects.select_related("tenant").order_by(
                "-created_at", "-pk"
            )
            action = (request.query_params.get("action") or "").strip()
            actor = (request.query_params.get("actor") or "").strip()
            tenant_id = (request.query_params.get("tenant") or "").strip()
            target_type = (request.query_params.get("target_type") or "").strip()
            search = (request.query_params.get("search") or "").strip()
            from_d = parse_date(request.query_params.get("from_date") or "")
            to_d = parse_date(request.query_params.get("to_date") or "")

            if action:
                qs = qs.filter(action__icontains=action)
            if actor:
                qs = qs.filter(actor_email__icontains=actor)
            if tenant_id:
                qs = qs.filter(tenant_id=tenant_id)
            if target_type:
                qs = qs.filter(target_type__iexact=target_type)
            if from_d:
                qs = qs.filter(created_at__date__gte=from_d)
            if to_d:
                qs = qs.filter(created_at__date__lte=to_d)
            if search:
                qs = qs.filter(
                    Q(action__icontains=search)
                    | Q(actor_email__icontains=search)
                    | Q(target_type__icontains=search)
                    | Q(target_id__icontains=search)
                    | Q(tenant__name__icontains=search)
                )

            paginator = CursorPagination()
            paginator.ordering = "-created_at"
            page = paginator.paginate_queryset(qs, request, view=self)
            items = AuditLogSerializer(page if page is not None else qs[:50], many=True).data
            pagination = paginator.get_pagination_metadata() if page is not None else None
        return list_success_response(
            items=items,
            pagination=pagination,
            message="Audit logs retrieved.",
        )


class PlatformAuditLogDetailView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.audit_logs", "view")
    ]

    def get(self, request, pk):
        with schema_context(get_public_schema_name()):
            log = get_object_or_404(
                TenantAuditLog.objects.select_related("tenant"), pk=pk
            )
            data = AuditLogSerializer(log).data
        return success_response(data=data, message="Audit log retrieved.")


class PlatformSubscriptionSerializer(serializers.ModelSerializer):
    tenant_id = serializers.UUIDField(read_only=True)
    tenant_name = serializers.CharField(source="tenant.name", read_only=True)
    tenant_slug = serializers.CharField(source="tenant.slug", read_only=True)
    software_product_slug = serializers.CharField(
        source="software_product.slug", read_only=True
    )
    software_product_name = serializers.CharField(
        source="software_product.name", read_only=True
    )
    package_slug = serializers.CharField(source="package.slug", read_only=True)
    package_name = serializers.CharField(source="package.name", read_only=True)
    price_monthly = serializers.DecimalField(
        source="package.price_monthly", max_digits=10, decimal_places=2, read_only=True
    )
    price_yearly = serializers.DecimalField(
        source="package.price_yearly", max_digits=10, decimal_places=2, read_only=True
    )

    class Meta:
        model = TenantProductSubscription
        fields = [
            "id",
            "tenant_id",
            "tenant_name",
            "tenant_slug",
            "software_product_slug",
            "software_product_name",
            "package_slug",
            "package_name",
            "price_monthly",
            "price_yearly",
            "status",
            "billing_cycle",
            "current_period_start",
            "current_period_end",
            "cancelled_at",
            "created_at",
            "updated_at",
        ]


class PlatformSubscriptionListView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsPlatformFeaturePermission.require("platform.subscriptions", "edit")()]
        return [IsPlatformFeaturePermission.require("platform.subscriptions", "view")()]

    def get(self, request):
        with schema_context(get_public_schema_name()):
            qs = TenantProductSubscription.objects.select_related(
                "tenant", "package", "software_product"
            ).order_by("-created_at", "-pk")
            st = (request.query_params.get("status") or "").strip()
            pkg = (request.query_params.get("package") or "").strip()
            tenant_id = (request.query_params.get("tenant") or "").strip()
            search = (request.query_params.get("search") or "").strip()
            if st:
                qs = qs.filter(status=st)
            if pkg:
                qs = qs.filter(package__slug=pkg)
            if tenant_id:
                qs = qs.filter(tenant_id=tenant_id)
            if search:
                qs = qs.filter(
                    Q(tenant__name__icontains=search)
                    | Q(tenant__slug__icontains=search)
                    | Q(package__name__icontains=search)
                )
            paginator = CursorPagination()
            paginator.ordering = "-created_at"
            page = paginator.paginate_queryset(qs, request, view=self)
            items = PlatformSubscriptionSerializer(
                page if page is not None else qs[:50], many=True
            ).data
            pagination = paginator.get_pagination_metadata() if page is not None else None
        return list_success_response(
            items=items, pagination=pagination, message="Subscriptions retrieved."
        )


class PlatformSubscriptionDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsPlatformFeaturePermission.require("platform.subscriptions", "view")()]
        return [IsPlatformFeaturePermission.require("platform.subscriptions", "edit")()]

    def get(self, request, pk):
        with schema_context(get_public_schema_name()):
            sub = get_object_or_404(
                TenantProductSubscription.objects.select_related(
                    "tenant", "package", "software_product"
                ),
                pk=pk,
            )
            data = PlatformSubscriptionSerializer(sub).data
        return success_response(data=data, message="Subscription retrieved.")

    def patch(self, request, pk):
        with schema_context(get_public_schema_name()):
            sub = get_object_or_404(
                TenantProductSubscription.objects.select_related(
                    "tenant", "package", "software_product"
                ),
                pk=pk,
            )
            update_fields = []
            if "status" in request.data:
                new_status = str(request.data["status"])
                valid = {c[0] for c in TenantProductSubscription.STATUS_CHOICES}
                if new_status not in valid:
                    return error_response(
                        message="Invalid subscription status.",
                        error_code=str(ErrorCode.VALIDATION_ERROR),
                        http_status=status.HTTP_400_BAD_REQUEST,
                    )
                sub.status = new_status
                update_fields.append("status")
                if new_status == TenantProductSubscription.STATUS_CANCELLED:
                    sub.cancelled_at = timezone.now()
                    update_fields.append("cancelled_at")
                elif new_status == TenantProductSubscription.STATUS_ACTIVE:
                    sub.cancelled_at = None
                    update_fields.append("cancelled_at")
            if "package_slug" in request.data:
                pkg = Package.objects.filter(
                    slug=str(request.data["package_slug"]), is_active=True
                ).first()
                if pkg is None:
                    return error_response(
                        message="Package not found.",
                        error_code=str(ErrorCode.NOT_FOUND),
                        http_status=status.HTTP_404_NOT_FOUND,
                    )
                sub.package = pkg
                update_fields.append("package")
            if "billing_cycle" in request.data:
                sub.billing_cycle = str(request.data["billing_cycle"])
                update_fields.append("billing_cycle")
            if "current_period_end" in request.data:
                sub.current_period_end = request.data["current_period_end"]
                update_fields.append("current_period_end")
            if update_fields:
                update_fields.append("updated_at")
                sub.save(update_fields=update_fields)
                tenant: Tenant = sub.tenant
                tenant.plan = sub.package.slug
                tenant.is_trial = sub.status == TenantProductSubscription.STATUS_TRIAL
                tenant.save(update_fields=["plan", "is_trial", "updated_at"])
                sync_tenant_denormalized_limits(tenant)
                _sync_tenant_features_from_subscriptions(tenant)
            data = PlatformSubscriptionSerializer(sub).data
        TenantAuditService.log(
            request=request,
            action="platform.subscription.updated",
            tenant=sub.tenant,
            target_type="subscription",
            target_id=sub.id,
            metadata={"status": sub.status, "package": sub.package.slug},
        )
        return success_response(data=data, message="Subscription updated.")


class ContactInquiryAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactInquiry
        fields = [
            "id",
            "name",
            "email",
            "company",
            "phone",
            "plan_interest",
            "message",
            "status",
            "notes",
            "created_at",
            "updated_at",
        ]


class PlatformInquiryListView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.tenants", "view")
    ]

    def get(self, request):
        with schema_context(get_public_schema_name()):
            qs = ContactInquiry.objects.all().order_by("-created_at", "-pk")
            st = (request.query_params.get("status") or "").strip()
            if st:
                qs = qs.filter(status=st)
            paginator = CursorPagination()
            paginator.ordering = "-created_at"
            page = paginator.paginate_queryset(qs, request, view=self)
            items = ContactInquiryAdminSerializer(
                page if page is not None else qs[:50], many=True
            ).data
            pagination = paginator.get_pagination_metadata() if page is not None else None
        return list_success_response(
            items=items, pagination=pagination, message="Inquiries retrieved."
        )


class PlatformInquiryDetailView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.tenants", "edit")
    ]

    def patch(self, request, pk):
        with schema_context(get_public_schema_name()):
            inquiry = get_object_or_404(ContactInquiry, pk=pk)
            serializer = ContactInquiryAdminSerializer(
                inquiry, data=request.data, partial=True
            )
            serializer.is_valid(raise_exception=True)
            inquiry = serializer.save()
            data = ContactInquiryAdminSerializer(inquiry).data
        return success_response(data=data, message="Inquiry updated.")
