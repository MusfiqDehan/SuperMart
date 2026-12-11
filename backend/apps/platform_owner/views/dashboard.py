"""Platform owner dashboard overview, MRR/ARR analytics, and recent activity."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone
from django.utils.dateparse import parse_date
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework.views import APIView

from apps.billing.models import TenantProductSubscription, TenantSubscriptionInvoice
from apps.tenancy.models import PlatformSettings, Tenant, TenantAuditLog
from apps.tenancy.permissions import IsPlatformFeaturePermission
from shared.responses import success_response


class PlatformDashboardOverviewView(APIView):
    permission_classes = [
        IsPlatformFeaturePermission.require("platform.dashboard", "view")
    ]

    def get(self, request):
        now = timezone.now()
        from_raw = (request.query_params.get("from_date") or "").strip()
        to_raw = (request.query_params.get("to_date") or "").strip()
        from_d = parse_date(from_raw) if from_raw else None
        to_d = parse_date(to_raw) if to_raw else None

        window_end = (
            timezone.make_aware(
                timezone.datetime.combine(to_d, timezone.datetime.max.time())
            )
            if to_d
            else now
        )
        window_start = (
            timezone.make_aware(
                timezone.datetime.combine(from_d, timezone.datetime.min.time())
            )
            if from_d
            else window_end - timedelta(days=30)
        )
        span = max(window_end - window_start, timedelta(days=1))
        prev_start = window_start - span
        prev_end = window_start

        public = get_public_schema_name()
        with schema_context(public):
            tenants_qs = Tenant.objects.exclude(schema_name=public)
            total_tenants = tenants_qs.count()
            active_tenants = tenants_qs.filter(status="active", is_enabled=True).count()
            trial_tenants = tenants_qs.filter(status="trial", is_enabled=True).count()
            suspended_tenants = tenants_qs.filter(
                Q(status="suspended") | Q(is_enabled=False)
            ).count()
            cancelled_tenants = tenants_qs.filter(status="cancelled").count()

            new_registrations = tenants_qs.filter(
                created_at__gte=window_start, created_at__lte=window_end
            ).count()
            prev_registrations = tenants_qs.filter(
                created_at__gte=prev_start, created_at__lt=prev_end
            ).count()

            active_subs = TenantProductSubscription.objects.filter(
                status__in=[
                    TenantProductSubscription.STATUS_ACTIVE,
                    TenantProductSubscription.STATUS_TRIAL,
                ]
            ).select_related("package")
            total_subscriptions = active_subs.count()

            mrr = Decimal("0.00")
            dist_map: dict[str, dict] = {}
            for sub in active_subs:
                pkg = sub.package
                entry = dist_map.setdefault(
                    pkg.slug,
                    {"package_slug": pkg.slug, "package_name": pkg.name, "count": 0},
                )
                entry["count"] += 1
                if sub.status == TenantProductSubscription.STATUS_ACTIVE:
                    if sub.billing_cycle == "yearly":
                        mrr += (pkg.price_yearly / Decimal("12")).quantize(
                            Decimal("0.01")
                        )
                    else:
                        mrr += pkg.price_monthly

            paid_invoices = TenantSubscriptionInvoice.objects.filter(
                status=TenantSubscriptionInvoice.STATUS_SUCCESS
            )
            total_revenue = paid_invoices.aggregate(total=Sum("amount"))[
                "total"
            ] or Decimal("0.00")
            period_revenue = paid_invoices.filter(
                created_at__gte=window_start, created_at__lte=window_end
            ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
            prev_revenue = paid_invoices.filter(
                created_at__gte=prev_start, created_at__lt=prev_end
            ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
            total_transactions = TenantSubscriptionInvoice.objects.count()

            twelve_months_ago = now - timedelta(days=365)
            growth_rows = (
                tenants_qs.filter(created_at__gte=twelve_months_ago)
                .annotate(month=TruncMonth("created_at"))
                .values("month")
                .annotate(count=Count("id"))
                .order_by("month")
            )
            tenant_growth = [
                {
                    "period_key": row["month"].strftime("%Y-%m"),
                    "label": row["month"].strftime("%b %Y"),
                    "new_tenants": row["count"],
                }
                for row in growth_rows
                if row["month"]
            ]

            rev_rows = (
                paid_invoices.filter(created_at__gte=twelve_months_ago)
                .annotate(month=TruncMonth("created_at"))
                .values("month")
                .annotate(total=Sum("amount"), transactions=Count("id"))
                .order_by("month")
            )
            revenue_series = [
                {
                    "period_key": row["month"].strftime("%Y-%m"),
                    "label": row["month"].strftime("%b %Y"),
                    "revenue": str(row["total"] or Decimal("0.00")),
                    "transactions": row["transactions"],
                }
                for row in rev_rows
                if row["month"]
            ]

            recent_logs = TenantAuditLog.objects.select_related("tenant").order_by(
                "-created_at"
            )[:15]
            recent_activity = [
                {
                    "id": str(log.id),
                    "action": log.action,
                    "actor_email": log.actor_email,
                    "tenant_name": log.tenant.name if log.tenant else "",
                    "target_type": log.target_type,
                    "target_id": log.target_id,
                    "created_at": log.created_at,
                }
                for log in recent_logs
            ]

            ps = PlatformSettings.objects.first()
            currency = ps.default_currency if ps else "USD"

        return success_response(
            data={
                "currency": currency,
                "kpis": {
                    "total_tenants": total_tenants,
                    "active_tenants": active_tenants,
                    "trial_tenants": trial_tenants,
                    "suspended_tenants": suspended_tenants,
                    "cancelled_tenants": cancelled_tenants,
                    "total_subscriptions": total_subscriptions,
                    "mrr": str(mrr),
                    "arr": str((mrr * Decimal("12")).quantize(Decimal("0.01"))),
                    "total_revenue": str(total_revenue),
                    "period_revenue": str(period_revenue),
                    "total_transactions": total_transactions,
                    "new_registrations": new_registrations,
                },
                "comparison": {
                    "previous_registrations": prev_registrations,
                    "previous_revenue": str(prev_revenue),
                },
                "tenant_growth": tenant_growth,
                "revenue_series": revenue_series,
                "subscription_distribution": list(dist_map.values()),
                "recent_activity": recent_activity,
            },
            message="Platform dashboard overview retrieved.",
        )
