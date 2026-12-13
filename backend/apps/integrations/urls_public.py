"""Public-schema URLs for Google OAuth, bKash Merchant, Stripe callbacks, and webhooks."""

from django.urls import path

from apps.integrations.views.public import (
    BkashMerchantCallbackView,
    GoogleOAuthCallbackView,
    GoogleOAuthHandoffExchangeView,
    GoogleOAuthStartView,
    PathaoWebhookView,
    SteadFastWebhookView,
    StripeCallbackView,
    StripePlatformWebhookView,
    StripeTenantWebhookView,
)

urlpatterns = [
    path("google/start/", GoogleOAuthStartView.as_view(), name="public-google-start"),
    path("google/callback/", GoogleOAuthCallbackView.as_view(), name="public-google-callback"),
    path(
        "google/handoff/exchange/",
        GoogleOAuthHandoffExchangeView.as_view(),
        name="public-google-handoff-exchange",
    ),
    path("bkash/callback/", BkashMerchantCallbackView.as_view(), name="public-bkash-callback"),
    path("stripe/callback/", StripeCallbackView.as_view(), name="public-stripe-callback"),
    path(
        "webhooks/stripe/platform/",
        StripePlatformWebhookView.as_view(),
        name="stripe-platform-webhook",
    ),
    path(
        "webhooks/stripe/<slug:tenant_slug>/",
        StripeTenantWebhookView.as_view(),
        name="stripe-tenant-webhook",
    ),
    path(
        "webhooks/steadfast/<slug:tenant_slug>/<str:token>/",
        SteadFastWebhookView.as_view(),
        name="steadfast-webhook",
    ),
    path(
        "webhooks/pathao/<slug:tenant_slug>/",
        PathaoWebhookView.as_view(),
        name="pathao-webhook",
    ),
]
