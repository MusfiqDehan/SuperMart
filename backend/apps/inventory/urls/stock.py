from django.urls import path

from apps.inventory.views.stock import (
    ReplenishmentOptionsView,
    StockAdjustmentDetailView,
    StockAdjustmentListCreateView,
    StockLevelDetailView,
    StockLevelListCreateView,
    StockMovementListView,
    StockRequestDetailView,
    StockRequestListCreateView,
    StockTransferDetailView,
    StockTransferListCreateView,
)

urlpatterns = [
    path("stock-levels/", StockLevelListCreateView.as_view(), name="stock-level-list"),
    path(
        "stock-levels/<uuid:pk>/",
        StockLevelDetailView.as_view(),
        name="stock-level-detail",
    ),
    path(
        "stock-adjustments/",
        StockAdjustmentListCreateView.as_view(),
        name="stock-adjustment-list",
    ),
    path(
        "stock-adjustments/<uuid:pk>/",
        StockAdjustmentDetailView.as_view(),
        name="stock-adjustment-detail",
    ),
    path(
        "stock-transfers/",
        StockTransferListCreateView.as_view(),
        name="stock-transfer-list",
    ),
    path(
        "stock-transfers/<uuid:pk>/",
        StockTransferDetailView.as_view(),
        name="stock-transfer-detail",
    ),
    path(
        "stock-requests/",
        StockRequestListCreateView.as_view(),
        name="stock-request-list",
    ),
    path(
        "stock-requests/<uuid:pk>/",
        StockRequestDetailView.as_view(),
        name="stock-request-detail",
    ),
    path(
        "stock-movements/", StockMovementListView.as_view(), name="stock-movement-list"
    ),
    path(
        "replenishment-options/",
        ReplenishmentOptionsView.as_view(),
        name="replenishment-options",
    ),
]
