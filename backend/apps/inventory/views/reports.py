"""Unified POS + E-commerce tenant reporting endpoints with optional CSV export."""

from __future__ import annotations

import csv
from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework.views import APIView

from apps.access.permissions import HasFeaturePermission
from apps.ecommerce.models import EcommerceOrder, EcommerceOrderLine
from apps.inventory.models import Customer, Sale, SaleLine, StockLevel
from shared.responses import success_response
from shared.tenancy.helpers import scope_queryset_by_branch_access


def _parse_date_range(request):
    now = timezone.now()
    from_d = parse_date((request.query_params.get("from") or request.query_params.get("from_date") or "").strip())
    to_d = parse_date((request.query_params.get("to") or request.query_params.get("to_date") or "").strip())
    end_dt = (
        timezone.make_aware(timezone.datetime.combine(to_d, timezone.datetime.max.time()))
        if to_d
        else now
    )
    start_dt = (
        timezone.make_aware(timezone.datetime.combine(from_d, timezone.datetime.min.time()))
        if from_d
        else end_dt - timedelta(days=30)
    )
    return start_dt, end_dt


_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _sanitize_csv_cell(value):
    if isinstance(value, str) and value and value[0] in _CSV_FORMULA_PREFIXES:
        return f"'{value}"
    return value


def _csv_response(filename: str, headers: list[str], rows: list[list]):
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for r in rows:
        writer.writerow([_sanitize_csv_cell(cell) for cell in r])
    resp = HttpResponse(buf.getvalue(), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


class UnifiedSalesReportView(APIView):
    permission_classes = [HasFeaturePermission.require("dashboard", "view")]

    def get(self, request):
        start_dt, end_dt = _parse_date_range(request)
        branch = request.query_params.get("branch")
        channel = (request.query_params.get("channel") or "all").lower()

        pos_qs = scope_queryset_by_branch_access(
            Sale.objects.filter(
                status=Sale.STATUS_COMPLETED,
                created_at__gte=start_dt,
                created_at__lte=end_dt,
            ),
            request.user,
            branch_filter_id=branch,
        )
        ecom_qs = scope_queryset_by_branch_access(
            EcommerceOrder.objects.filter(
                status__in=[
                    EcommerceOrder.STATUS_CONFIRMED,
                    EcommerceOrder.STATUS_FULFILLING,
                    EcommerceOrder.STATUS_FULFILLED,
                ],
                created_at__gte=start_dt,
                created_at__lte=end_dt,
            ),
            request.user,
            branch_filter_id=branch,
        )

        pos_agg = (
            pos_qs.aggregate(total=Sum("total"), orders=Count("id"))
            if channel in ("all", "pos")
            else {"total": Decimal("0"), "orders": 0}
        )
        ecom_agg = (
            ecom_qs.aggregate(total=Sum("grand_total"), orders=Count("id"))
            if channel in ("all", "ecommerce", "online")
            else {"total": Decimal("0"), "orders": 0}
        )

        pos_total = pos_agg["total"] or Decimal("0.00")
        ecom_total = ecom_agg["total"] or Decimal("0.00")
        pos_orders = int(pos_agg["orders"] or 0)
        ecom_orders = int(ecom_agg["orders"] or 0)

        by_day: dict[str, dict] = {}
        if channel in ("all", "pos"):
            for row in (
                pos_qs.annotate(day=TruncDate("created_at"))
                .values("day")
                .annotate(total=Sum("total"), orders=Count("id"))
            ):
                key = row["day"].isoformat()
                entry = by_day.setdefault(
                    key, {"date": key, "pos_sales": Decimal("0"), "online_sales": Decimal("0"), "orders": 0}
                )
                entry["pos_sales"] += row["total"] or Decimal("0")
                entry["orders"] += row["orders"]
        if channel in ("all", "ecommerce", "online"):
            for row in (
                ecom_qs.annotate(day=TruncDate("created_at"))
                .values("day")
                .annotate(total=Sum("grand_total"), orders=Count("id"))
            ):
                key = row["day"].isoformat()
                entry = by_day.setdefault(
                    key, {"date": key, "pos_sales": Decimal("0"), "online_sales": Decimal("0"), "orders": 0}
                )
                entry["online_sales"] += row["total"] or Decimal("0")
                entry["orders"] += row["orders"]

        series = [
            {
                "date": d,
                "pos_sales": str(v["pos_sales"]),
                "online_sales": str(v["online_sales"]),
                "total_sales": str(v["pos_sales"] + v["online_sales"]),
                "orders": v["orders"],
            }
            for d, v in sorted(by_day.items())
        ]

        if (request.query_params.get("format") or "").lower() == "csv":
            return _csv_response(
                "sales-report.csv",
                ["Date", "POS Sales", "Online Sales", "Total Sales", "Orders"],
                [[s["date"], s["pos_sales"], s["online_sales"], s["total_sales"], s["orders"]] for s in series],
            )

        total_sales = pos_total + ecom_total
        total_orders = pos_orders + ecom_orders
        avg_order = (total_sales / total_orders).quantize(Decimal("0.01")) if total_orders else Decimal("0.00")
        return success_response(
            data={
                "summary": {
                    "total_sales": str(total_sales),
                    "pos_sales": str(pos_total),
                    "online_sales": str(ecom_total),
                    "total_orders": total_orders,
                    "pos_orders": pos_orders,
                    "online_orders": ecom_orders,
                    "avg_order_value": str(avg_order),
                },
                "series": series,
            },
            message="Sales report retrieved.",
        )


class ProductPerformanceReportView(APIView):
    permission_classes = [HasFeaturePermission.require("dashboard", "view")]

    def get(self, request):
        start_dt, end_dt = _parse_date_range(request)
        branch = request.query_params.get("branch")

        pos_lines = scope_queryset_by_branch_access(
            SaleLine.objects.filter(
                sale__status=Sale.STATUS_COMPLETED,
                sale__created_at__gte=start_dt,
                sale__created_at__lte=end_dt,
            ),
            request.user,
            branch_field="sale__branch_id",
            branch_filter_id=branch,
        )
        ecom_lines = scope_queryset_by_branch_access(
            EcommerceOrderLine.objects.filter(
                order__status__in=[
                    EcommerceOrder.STATUS_CONFIRMED,
                    EcommerceOrder.STATUS_FULFILLING,
                    EcommerceOrder.STATUS_FULFILLED,
                ],
                order__created_at__gte=start_dt,
                order__created_at__lte=end_dt,
            ),
            request.user,
            branch_field="order__branch_id",
            branch_filter_id=branch,
        )

        agg: dict[str, dict] = {}
        for row in (
            pos_lines.values("product_id", "product__name", "product__sku")
            .annotate(qty=Sum("quantity"), rev=Sum("line_total"))
        ):
            pid = str(row["product_id"])
            entry = agg.setdefault(
                pid,
                {
                    "product_id": pid,
                    "product_name": row["product__name"] or "",
                    "product_sku": row["product__sku"] or "",
                    "pos_qty": Decimal("0"),
                    "online_qty": Decimal("0"),
                    "revenue": Decimal("0"),
                },
            )
            entry["pos_qty"] += row["qty"] or Decimal("0")
            entry["revenue"] += row["rev"] or Decimal("0")

        for row in (
            ecom_lines.exclude(product_id__isnull=True)
            .values("product_id", "name", "sku")
            .annotate(qty=Sum("quantity"), rev=Sum("line_total"))
        ):
            pid = str(row["product_id"])
            entry = agg.setdefault(
                pid,
                {
                    "product_id": pid,
                    "product_name": row["name"] or "",
                    "product_sku": row["sku"] or "",
                    "pos_qty": Decimal("0"),
                    "online_qty": Decimal("0"),
                    "revenue": Decimal("0"),
                },
            )
            entry["online_qty"] += row["qty"] or Decimal("0")
            entry["revenue"] += row["rev"] or Decimal("0")

        items = [
            {
                "product_id": v["product_id"],
                "product_name": v["product_name"],
                "product_sku": v["product_sku"],
                "pos_quantity": str(v["pos_qty"]),
                "online_quantity": str(v["online_qty"]),
                "total_quantity": str(v["pos_qty"] + v["online_qty"]),
                "revenue": str(v["revenue"]),
            }
            for v in sorted(agg.values(), key=lambda x: x["revenue"], reverse=True)[:100]
        ]

        if (request.query_params.get("format") or "").lower() == "csv":
            return _csv_response(
                "product-performance-report.csv",
                ["SKU", "Product", "POS Qty", "Online Qty", "Total Qty", "Revenue"],
                [[i["product_sku"], i["product_name"], i["pos_quantity"], i["online_quantity"], i["total_quantity"], i["revenue"]] for i in items],
            )
        return success_response(data={"items": items}, message="Product report retrieved.")


class InventoryValuationReportView(APIView):
    permission_classes = [HasFeaturePermission.require("inventory", "view")]

    def get(self, request):
        branch = request.query_params.get("branch")
        qs = scope_queryset_by_branch_access(
            StockLevel.objects.select_related("product", "branch", "warehouse"),
            request.user,
            branch_filter_id=branch,
        )
        items = []
        total_units = Decimal("0")
        total_cost_value = Decimal("0")
        total_retail_value = Decimal("0")
        low_stock_count = 0
        for lvl in qs[:300]:
            qty = lvl.quantity or Decimal("0")
            cost_val = (qty * (lvl.product.cost or Decimal("0"))).quantize(Decimal("0.01"))
            retail_val = (qty * (lvl.product.price or Decimal("0"))).quantize(Decimal("0.01"))
            total_units += qty
            total_cost_value += cost_val
            total_retail_value += retail_val
            is_low = qty <= (lvl.qty_alert or Decimal("0"))
            if is_low:
                low_stock_count += 1
            items.append(
                {
                    "id": str(lvl.id),
                    "product_sku": lvl.product.sku,
                    "product_name": lvl.product.name,
                    "location_type": lvl.location_type,
                    "location_name": lvl.branch.name if lvl.branch_id else (lvl.warehouse.name if lvl.warehouse_id else ""),
                    "quantity": str(qty),
                    "qty_alert": str(lvl.qty_alert),
                    "is_low_stock": is_low,
                    "cost_value": str(cost_val),
                    "retail_value": str(retail_val),
                }
            )
        if (request.query_params.get("format") or "").lower() == "csv":
            return _csv_response(
                "inventory-report.csv",
                ["SKU", "Product", "Location", "Quantity", "Alert Level", "Cost Value", "Retail Value"],
                [[i["product_sku"], i["product_name"], i["location_name"], i["quantity"], i["qty_alert"], i["cost_value"], i["retail_value"]] for i in items],
            )
        return success_response(
            data={
                "summary": {
                    "total_units": str(total_units),
                    "total_cost_value": str(total_cost_value),
                    "total_retail_value": str(total_retail_value),
                    "low_stock_count": low_stock_count,
                    "sku_rows": len(items),
                },
                "items": items,
            },
            message="Inventory report retrieved.",
        )


class CustomerReportView(APIView):
    permission_classes = [HasFeaturePermission.require("customers", "view")]

    def get(self, request):
        branch = request.query_params.get("branch")
        customers_qs = scope_queryset_by_branch_access(
            Customer.objects.filter(is_active=True),
            request.user,
            branch_field="branch_id",
            branch_filter_id=branch,
        ).order_by("-created_at")[:200]
        customers = list(customers_qs)
        customer_ids = [c.id for c in customers]

        pos_map: dict = {}
        ecom_map: dict = {}
        if customer_ids:
            for row in (
                Sale.objects.filter(
                    customer_id__in=customer_ids, status=Sale.STATUS_COMPLETED
                )
                .values("customer_id")
                .annotate(total=Sum("total"), count=Count("id"))
            ):
                pos_map[row["customer_id"]] = (
                    row["total"] or Decimal("0"),
                    int(row["count"] or 0),
                )
            for row in (
                EcommerceOrder.objects.filter(
                    customer_id__in=customer_ids,
                    status__in=[
                        EcommerceOrder.STATUS_CONFIRMED,
                        EcommerceOrder.STATUS_FULFILLING,
                        EcommerceOrder.STATUS_FULFILLED,
                    ],
                )
                .values("customer_id")
                .annotate(total=Sum("grand_total"), count=Count("id"))
            ):
                ecom_map[row["customer_id"]] = (
                    row["total"] or Decimal("0"),
                    int(row["count"] or 0),
                )

        items = []
        for c in customers:
            pos_total, pos_cnt = pos_map.get(c.id, (Decimal("0"), 0))
            ecom_total, ecom_cnt = ecom_map.get(c.id, (Decimal("0"), 0))
            spent = pos_total + ecom_total
            orders = pos_cnt + ecom_cnt
            items.append(
                {
                    "id": str(c.id),
                    "name": c.name,
                    "email": c.email,
                    "phone": c.phone,
                    "order_count": orders,
                    "total_spent": str(spent),
                }
            )
        items.sort(key=lambda x: Decimal(x["total_spent"]), reverse=True)
        if (request.query_params.get("format") or "").lower() == "csv":
            return _csv_response(
                "customer-report.csv",
                ["Name", "Email", "Phone", "Orders", "Total Spent"],
                [[i["name"], i["email"], i["phone"], i["order_count"], i["total_spent"]] for i in items],
            )
        return success_response(data={"items": items}, message="Customer report retrieved.")


class OrderReportView(APIView):
    permission_classes = [HasFeaturePermission.require("dashboard", "view")]

    def get(self, request):
        start_dt, end_dt = _parse_date_range(request)
        branch = request.query_params.get("branch")
        pos_qs = scope_queryset_by_branch_access(
            Sale.objects.filter(created_at__gte=start_dt, created_at__lte=end_dt),
            request.user,
            branch_filter_id=branch,
        )
        ecom_qs = scope_queryset_by_branch_access(
            EcommerceOrder.objects.filter(created_at__gte=start_dt, created_at__lte=end_dt),
            request.user,
            branch_filter_id=branch,
        )
        pos_by_status = list(
            pos_qs.values("status").annotate(count=Count("id"), total=Sum("total"))
        )
        ecom_by_status = list(
            ecom_qs.values("status").annotate(count=Count("id"), total=Sum("grand_total"))
        )
        return success_response(
            data={
                "pos_by_status": [
                    {"status": r["status"], "count": r["count"], "total": str(r["total"] or Decimal("0"))}
                    for r in pos_by_status
                ],
                "ecommerce_by_status": [
                    {"status": r["status"], "count": r["count"], "total": str(r["total"] or Decimal("0"))}
                    for r in ecom_by_status
                ],
            },
            message="Order report retrieved.",
        )
