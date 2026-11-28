from django.urls import path

from apps.inventory.views.procurement import (
    GoodsReceiptCreateView,
    PurchaseOrderDetailView,
    PurchaseOrderListCreateView,
)

urlpatterns = [
    path(
        "purchase-orders/",
        PurchaseOrderListCreateView.as_view(),
        name="purchase-order-list",
    ),
    path(
        "purchase-orders/<uuid:pk>/",
        PurchaseOrderDetailView.as_view(),
        name="purchase-order-detail",
    ),
    path(
        "goods-receipts/", GoodsReceiptCreateView.as_view(), name="goods-receipt-create"
    ),
]
