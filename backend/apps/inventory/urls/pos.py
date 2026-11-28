from django.urls import path

from apps.inventory.views.cash_register import (
    POSCashRegisterMovementView,
    POSCashRegisterOpenView,
    POSCashRegisterStatusView,
)
from apps.inventory.views.pos import (
    PaymentMethodDetailView,
    PaymentMethodListCreateView,
    POSCartValidateView,
    POSCheckoutView,
    POSConfigView,
    POSCustomerDetailView,
    POSCustomerListCreateView,
    POSOrderDetailView,
    POSOrderListView,
    POSProductCategoryCountsView,
    POSProductListView,
    POSProductScanView,
)
from apps.inventory.views.pos_today_summary import POSTodaySummaryView

app_name = "pos"

urlpatterns = [
    path("products/", POSProductListView.as_view(), name="pos-product-list"),
    path(
        "products/category-counts/",
        POSProductCategoryCountsView.as_view(),
        name="pos-product-category-counts",
    ),
    path("products/scan/", POSProductScanView.as_view(), name="pos-product-scan"),
    path(
        "payment-methods/",
        PaymentMethodListCreateView.as_view(),
        name="pos-payment-method-list",
    ),
    path(
        "payment-methods/<uuid:pk>/",
        PaymentMethodDetailView.as_view(),
        name="pos-payment-method-detail",
    ),
    path("config/", POSConfigView.as_view(), name="pos-config"),
    path("customers/", POSCustomerListCreateView.as_view(), name="pos-customer-list"),
    path(
        "customers/<uuid:pk>/",
        POSCustomerDetailView.as_view(),
        name="pos-customer-detail",
    ),
    path("cart/validate/", POSCartValidateView.as_view(), name="pos-cart-validate"),
    path("checkout/", POSCheckoutView.as_view(), name="pos-checkout"),
    path(
        "cash-register/", POSCashRegisterStatusView.as_view(), name="pos-cash-register"
    ),
    path(
        "cash-register/open/",
        POSCashRegisterOpenView.as_view(),
        name="pos-cash-register-open",
    ),
    path(
        "cash-register/movements/",
        POSCashRegisterMovementView.as_view(),
        name="pos-cash-register-movements",
    ),
    path("today-summary/", POSTodaySummaryView.as_view(), name="pos-today-summary"),
    path("orders/", POSOrderListView.as_view(), name="pos-order-list"),
    path("orders/<uuid:pk>/", POSOrderDetailView.as_view(), name="pos-order-detail"),
]
