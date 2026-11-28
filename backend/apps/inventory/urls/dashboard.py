from django.urls import path

from apps.inventory.views.dashboard import (
    DashboardLowStockView,
    DashboardPendingActionsView,
    DashboardSalesView,
    DashboardSummaryView,
)

urlpatterns = [
    path(
        "dashboard/summary/", DashboardSummaryView.as_view(), name="dashboard-summary"
    ),
    path(
        "dashboard/low-stock/",
        DashboardLowStockView.as_view(),
        name="dashboard-low-stock",
    ),
    path(
        "dashboard/pending-actions/",
        DashboardPendingActionsView.as_view(),
        name="dashboard-pending-actions",
    ),
    path(
        "dashboard/sales/",
        DashboardSalesView.as_view(),
        name="dashboard-sales",
    ),
]
