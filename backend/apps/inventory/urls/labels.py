from django.urls import path

from apps.inventory.views.packaging import (
    BarcodeBulkAssignView,
    BarcodeGenerateView,
    BarcodeRenderView,
    BarcodeResolveView,
    LabelBatchView,
    LabelPresetDetailView,
    LabelPresetListCreateView,
    LabelPreviewView,
    ProductPackageAssignBarcodeView,
    ProductPackageDetailView,
    ProductPackageListCreateView,
    PublicScanView,
    ScanProfileDetailView,
    ScanProfileListCreateView,
)

urlpatterns = [
    path("packages/", ProductPackageListCreateView.as_view(), name="package-list"),
    path(
        "packages/<uuid:pk>/", ProductPackageDetailView.as_view(), name="package-detail"
    ),
    path(
        "packages/<uuid:pk>/assign-barcode/",
        ProductPackageAssignBarcodeView.as_view(),
        name="package-assign-barcode",
    ),
    path(
        "label-presets/", LabelPresetListCreateView.as_view(), name="label-preset-list"
    ),
    path(
        "label-presets/<uuid:pk>/",
        LabelPresetDetailView.as_view(),
        name="label-preset-detail",
    ),
    path(
        "scan-profiles/", ScanProfileListCreateView.as_view(), name="scan-profile-list"
    ),
    path(
        "scan-profiles/<uuid:pk>/",
        ScanProfileDetailView.as_view(),
        name="scan-profile-detail",
    ),
    path("labels/preview/", LabelPreviewView.as_view(), name="label-preview"),
    path("labels/batch/", LabelBatchView.as_view(), name="label-batch"),
    path(
        "barcodes/assign/", BarcodeBulkAssignView.as_view(), name="barcode-bulk-assign"
    ),
    path("barcodes/generate/", BarcodeGenerateView.as_view(), name="barcode-generate"),
    path("barcodes/render/", BarcodeRenderView.as_view(), name="barcode-render"),
    path("barcodes/resolve/", BarcodeResolveView.as_view(), name="barcode-resolve"),
    path(
        "public/scan/<str:code>/",
        PublicScanView.as_view(),
        name="public-scan",
    ),
]
