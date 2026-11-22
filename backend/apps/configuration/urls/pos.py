from django.urls import path

from apps.configuration.views.pos_receipt import (
    POSCheckoutReceiptConfigView,
    POSCheckoutReceiptEscPosView,
    POSCheckoutReceiptHtmlView,
    POSCheckoutReceiptPdfView,
    POSCheckoutReceiptRenderView,
    POSReceiptPrinterDeviceDetailView,
    POSReceiptPrinterDeviceListCreateView,
)

urlpatterns = [
    path(
        "checkout/receipt/",
        POSCheckoutReceiptConfigView.as_view(),
        name="pos-checkout-receipt-config",
    ),
    path(
        "checkout/receipt/devices/",
        POSReceiptPrinterDeviceListCreateView.as_view(),
        name="pos-checkout-receipt-device-list",
    ),
    path(
        "checkout/receipt/devices/<uuid:pk>/",
        POSReceiptPrinterDeviceDetailView.as_view(),
        name="pos-checkout-receipt-device-detail",
    ),
    path(
        "checkout/receipt/<uuid:sale_id>/",
        POSCheckoutReceiptRenderView.as_view(),
        name="pos-checkout-receipt-render",
    ),
    path(
        "checkout/receipt/<uuid:sale_id>/pdf/",
        POSCheckoutReceiptPdfView.as_view(),
        name="pos-checkout-receipt-pdf",
    ),
    path(
        "checkout/receipt/<uuid:sale_id>/html/",
        POSCheckoutReceiptHtmlView.as_view(),
        name="pos-checkout-receipt-html",
    ),
    path(
        "checkout/receipt/<uuid:sale_id>/escpos/",
        POSCheckoutReceiptEscPosView.as_view(),
        name="pos-checkout-receipt-escpos",
    ),
]
