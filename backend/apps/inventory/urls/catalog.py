from django.urls import path

from apps.inventory.views.catalog import (
    BrandDetailView,
    BrandListCreateView,
    CategoryDetailView,
    CategoryListCreateView,
    ExpiredProductListView,
    LowStockProductListView,
    ProductDetailView,
    ProductImageUploadView,
    ProductListCreateView,
    SubCategoryListView,
    UnitDetailView,
    UnitListCreateView,
    VariantAttributeDetailView,
    VariantAttributeListCreateView,
    WarrantyDetailView,
    WarrantyListCreateView,
)

urlpatterns = [
    path("categories/", CategoryListCreateView.as_view(), name="category-list"),
    path("categories/<uuid:pk>/", CategoryDetailView.as_view(), name="category-detail"),
    path("sub-categories/", SubCategoryListView.as_view(), name="sub-category-list"),
    path("brands/", BrandListCreateView.as_view(), name="brand-list"),
    path("brands/<uuid:pk>/", BrandDetailView.as_view(), name="brand-detail"),
    path("units/", UnitListCreateView.as_view(), name="unit-list"),
    path("units/<uuid:pk>/", UnitDetailView.as_view(), name="unit-detail"),
    path("warranties/", WarrantyListCreateView.as_view(), name="warranty-list"),
    path("warranties/<uuid:pk>/", WarrantyDetailView.as_view(), name="warranty-detail"),
    path(
        "variant-attributes/",
        VariantAttributeListCreateView.as_view(),
        name="variant-attribute-list",
    ),
    path(
        "variant-attributes/<uuid:pk>/",
        VariantAttributeDetailView.as_view(),
        name="variant-attribute-detail",
    ),
    path("products/", ProductListCreateView.as_view(), name="product-list"),
    path(
        "products/images/upload/",
        ProductImageUploadView.as_view(),
        name="product-image-upload",
    ),
    path("products/expired/", ExpiredProductListView.as_view(), name="product-expired"),
    path(
        "products/low-stock/",
        LowStockProductListView.as_view(),
        name="product-low-stock",
    ),
    path("products/<uuid:pk>/", ProductDetailView.as_view(), name="product-detail"),
]
