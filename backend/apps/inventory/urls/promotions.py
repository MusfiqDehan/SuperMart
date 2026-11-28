from django.urls import path

from apps.inventory.views.promotions import (
    CouponDetailView,
    CouponListCreateView,
    CouponValidateView,
    CustomerDetailView,
    CustomerListCreateView,
    CustomerLoyaltyView,
    GiftVoucherDetailView,
    GiftVoucherListCreateView,
    GiftVoucherValidateView,
    PromotionDetailView,
    PromotionListCreateView,
)

urlpatterns = [
    path("customers/", CustomerListCreateView.as_view(), name="customer-list"),
    path("customers/<uuid:pk>/", CustomerDetailView.as_view(), name="customer-detail"),
    path(
        "customers/<uuid:pk>/loyalty/",
        CustomerLoyaltyView.as_view(),
        name="customer-loyalty",
    ),
    path("promotions/", PromotionListCreateView.as_view(), name="promotion-list"),
    path(
        "promotions/<uuid:pk>/", PromotionDetailView.as_view(), name="promotion-detail"
    ),
    path("coupons/", CouponListCreateView.as_view(), name="coupon-list"),
    path("coupons/<uuid:pk>/", CouponDetailView.as_view(), name="coupon-detail"),
    path("coupons/validate/", CouponValidateView.as_view(), name="coupon-validate"),
    path(
        "gift-vouchers/", GiftVoucherListCreateView.as_view(), name="gift-voucher-list"
    ),
    path(
        "gift-vouchers/<uuid:pk>/",
        GiftVoucherDetailView.as_view(),
        name="gift-voucher-detail",
    ),
    path(
        "gift-vouchers/validate/",
        GiftVoucherValidateView.as_view(),
        name="gift-voucher-validate",
    ),
]
