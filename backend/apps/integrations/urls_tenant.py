"""Tenant-schema URLs for third-party integrations, OAuth start/callback, and courier dispatch."""

from django.urls import path

from apps.integrations.views.public import (
    BkashMerchantCallbackView,
    GoogleOAuthCallbackView,
    GoogleOAuthHandoffExchangeView,
    GoogleOAuthStartView,
)
from apps.integrations.views.tenant import (
    CourierOrderDispatchView,
    CourierShipmentSyncView,
    PathaoLocationsView,
    PathaoPriceQuoteView,
    SteadFastFraudCheckView,
    TenantBkashPersonalQrView,
    TenantIntegrationDetailView,
    TenantIntegrationsListView,
    TenantIntegrationTestView,
)

urlpatterns = [
    # Public OAuth & bKash callbacks reachable on tenant hosts
    path("google/start/", GoogleOAuthStartView.as_view(), name="tenant-google-start"),
    path("google/callback/", GoogleOAuthCallbackView.as_view(), name="tenant-google-callback"),
    path(
        "google/handoff/exchange/",
        GoogleOAuthHandoffExchangeView.as_view(),
        name="tenant-google-handoff-exchange",
    ),
    path("bkash/callback/", BkashMerchantCallbackView.as_view(), name="tenant-bkash-callback"),
    # Courier helper & fulfillment endpoints
    path(
        "steadfast/fraud-check/",
        SteadFastFraudCheckView.as_view(),
        name="steadfast-fraud-check",
    ),
    path("pathao/locations/", PathaoLocationsView.as_view(), name="pathao-locations"),
    path("pathao/price/", PathaoPriceQuoteView.as_view(), name="pathao-price"),
    path(
        "couriers/<slug:provider>/orders/<uuid:order_id>/dispatch/",
        CourierOrderDispatchView.as_view(),
        name="courier-order-dispatch",
    ),
    path(
        "couriers/shipments/<uuid:shipment_id>/sync/",
        CourierShipmentSyncView.as_view(),
        name="courier-shipment-sync",
    ),
    # bKash Personal QR asset upload
    path(
        "bkash_personal/qr/",
        TenantBkashPersonalQrView.as_view(),
        name="tenant-bkash-personal-qr",
    ),
    # Tenant Integrations Hub CRUD + Test
    path("", TenantIntegrationsListView.as_view(), name="tenant-integrations-list"),
    path("<slug:slug>/", TenantIntegrationDetailView.as_view(), name="tenant-integration-detail"),
    path(
        "<slug:slug>/test/",
        TenantIntegrationTestView.as_view(),
        name="tenant-integration-test",
    ),
]
