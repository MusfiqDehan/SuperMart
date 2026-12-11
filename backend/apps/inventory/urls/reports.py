from django.urls import path

from apps.inventory.views.reports import (
    CustomerReportView,
    InventoryValuationReportView,
    OrderReportView,
    ProductPerformanceReportView,
    UnifiedSalesReportView,
)

urlpatterns = [
    path("reports/sales/", UnifiedSalesReportView.as_view(), name="report-sales"),
    path("reports/products/", ProductPerformanceReportView.as_view(), name="report-products"),
    path("reports/inventory/", InventoryValuationReportView.as_view(), name="report-inventory"),
    path("reports/customers/", CustomerReportView.as_view(), name="report-customers"),
    path("reports/orders/", OrderReportView.as_view(), name="report-orders"),
]
