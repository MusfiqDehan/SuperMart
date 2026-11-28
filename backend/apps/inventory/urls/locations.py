from django.urls import path

from apps.inventory.views.locations import (
    SupplierDetailView,
    SupplierListCreateView,
    WarehouseDetailView,
    WarehouseListCreateView,
    WarehouseManagerAssignView,
)

urlpatterns = [
    path("warehouses/", WarehouseListCreateView.as_view(), name="warehouse-list"),
    path(
        "warehouses/<uuid:pk>/", WarehouseDetailView.as_view(), name="warehouse-detail"
    ),
    path(
        "warehouses/<uuid:pk>/assign-manager/",
        WarehouseManagerAssignView.as_view(),
        name="warehouse-assign-manager",
    ),
    path("suppliers/", SupplierListCreateView.as_view(), name="supplier-list"),
    path("suppliers/<uuid:pk>/", SupplierDetailView.as_view(), name="supplier-detail"),
]
