from django.urls import path

from apps.ecommerce.views.admin import (
    AdminEcommerceCartsView,
    AdminEcommerceCustomersView,
    AdminEcommerceOrderDetailView,
    AdminEcommerceOrdersView,
    AdminEcommerceProductsView,
    AdminEcommerceReviewsView,
    AdminEcommerceWishlistsView,
    AdminStorefrontSettingsView,
)
from apps.ecommerce.views.storefront import (
    StorefrontAuthLoginView,
    StorefrontAuthLogoutView,
    StorefrontAuthRegisterView,
    StorefrontCartView,
    StorefrontCatalogView,
    StorefrontCategoryView,
    StorefrontCheckoutView,
    StorefrontConfigView,
    StorefrontHomeView,
    StorefrontMeView,
    StorefrontOrderLookupView,
    StorefrontOrdersView,
    StorefrontProductView,
    StorefrontReviewView,
    StorefrontWishlistView,
)

urlpatterns = [
    path("storefront/config/", StorefrontConfigView.as_view(), name="storefront-config"),
    path("storefront/home/", StorefrontHomeView.as_view(), name="storefront-home"),
    path("storefront/catalog/", StorefrontCatalogView.as_view(), name="storefront-catalog"),
    path("storefront/product/", StorefrontProductView.as_view(), name="storefront-product"),
    path(
        "storefront/categories/",
        StorefrontCategoryView.as_view(),
        name="storefront-categories",
    ),
    path("storefront/cart/", StorefrontCartView.as_view(), name="storefront-cart"),
    path(
        "storefront/checkout/",
        StorefrontCheckoutView.as_view(),
        name="storefront-checkout",
    ),
    path(
        "storefront/auth/register/",
        StorefrontAuthRegisterView.as_view(),
        name="storefront-register",
    ),
    path(
        "storefront/auth/login/",
        StorefrontAuthLoginView.as_view(),
        name="storefront-login",
    ),
    path(
        "storefront/auth/logout/",
        StorefrontAuthLogoutView.as_view(),
        name="storefront-logout",
    ),
    path("storefront/me/", StorefrontMeView.as_view(), name="storefront-me"),
    path("storefront/orders/", StorefrontOrdersView.as_view(), name="storefront-orders"),
    path("storefront/order/", StorefrontOrderLookupView.as_view(), name="storefront-order"),
    path(
        "storefront/wishlist/",
        StorefrontWishlistView.as_view(),
        name="storefront-wishlist",
    ),
    path("storefront/reviews/", StorefrontReviewView.as_view(), name="storefront-reviews"),
    path(
        "admin/storefront/",
        AdminStorefrontSettingsView.as_view(),
        name="admin-storefront-settings",
    ),
    path(
        "admin/products/",
        AdminEcommerceProductsView.as_view(),
        name="admin-ecommerce-products",
    ),
    path(
        "admin/orders/",
        AdminEcommerceOrdersView.as_view(),
        name="admin-ecommerce-orders",
    ),
    path(
        "admin/orders/<uuid:order_id>/",
        AdminEcommerceOrderDetailView.as_view(),
        name="admin-ecommerce-order-detail",
    ),
    path(
        "admin/customers/",
        AdminEcommerceCustomersView.as_view(),
        name="admin-ecommerce-customers",
    ),
    path("admin/carts/", AdminEcommerceCartsView.as_view(), name="admin-ecommerce-carts"),
    path(
        "admin/wishlists/",
        AdminEcommerceWishlistsView.as_view(),
        name="admin-ecommerce-wishlists",
    ),
    path(
        "admin/reviews/",
        AdminEcommerceReviewsView.as_view(),
        name="admin-ecommerce-reviews",
    ),
]
