"""Today's POS sales summary for branch-scoped header widgets."""

from __future__ import annotations

from decimal import Decimal

from django.db.models import Count, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.branch.models import Branch
from apps.inventory.models import SaleLine
from apps.inventory.services.dashboard import DashboardService
from shared.db.time_bounds import local_day_bounds


def _format_decimal(value: Decimal) -> str:
    text = str(value)
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


class PosTodaySummaryService:
    @classmethod
    def get_summary(cls, *, branch: Branch, user) -> dict:
        start, end = local_day_bounds()
        today = timezone.localdate()
        sales_qs = DashboardService._scope_sales(user, str(branch.id)).filter(
            created_at__gte=start,
            created_at__lt=end,
        )
        agg = sales_qs.aggregate(
            total_sales=Coalesce(Sum("total"), Decimal("0")),
            transaction_count=Count("id"),
        )
        transaction_count = agg["transaction_count"] or 0
        total_sales = agg["total_sales"] or Decimal("0")
        avg_order_value = (
            (total_sales / transaction_count).quantize(Decimal("0.01"))
            if transaction_count
            else Decimal("0")
        )
        items_sold = SaleLine.objects.filter(
            sale__in=sales_qs,
            is_deleted=False,
        ).aggregate(total_qty=Coalesce(Sum("quantity"), Decimal("0")))["total_qty"]

        return {
            "branch_id": str(branch.id),
            "date": today.isoformat(),
            "total_sales": _format_decimal(total_sales),
            "transaction_count": transaction_count,
            "items_sold": _format_decimal(Decimal(str(items_sold or 0))),
            "avg_order_value": _format_decimal(avg_order_value),
        }
