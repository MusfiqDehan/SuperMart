from django.urls import path

from apps.ecommerce.views.payments import (
    EcommercePaymentCancelView,
    EcommercePaymentFailView,
    EcommercePaymentIPNView,
    EcommercePaymentSuccessView,
)

urlpatterns = [
    path("success/", EcommercePaymentSuccessView.as_view(), name="ecommerce-pay-success"),
    path("fail/", EcommercePaymentFailView.as_view(), name="ecommerce-pay-fail"),
    path("cancel/", EcommercePaymentCancelView.as_view(), name="ecommerce-pay-cancel"),
    path("ipn/", EcommercePaymentIPNView.as_view(), name="ecommerce-pay-ipn"),
]
