"""Public-schema URLs for Google OAuth, bKash Merchant, Stripe callbacks, and webhooks."""

from django.urls import path

from apps.integrations.views.public import (
    BkashMerchantCallbackView,
    GoogleOAuthCallbackView,
    GoogleOAuthHandoffExchangeView,
    GoogleOAuthStartView,
    MetaChannelOAuthCallbackView,
    MetaDataDeletionView,
    MetaOAuthCallbackView,
    MetaOAuthHandoffExchangeView,
    MetaOAuthStartView,
    MetaWebhookView,
    PathaoWebhookView,
    SteadFastWebhookView,
    StripeCallbackView,
    StripePlatformWebhookView,
    StripeTenantWebhookView,
    ThreadsOAuthCallbackView,
)

urlpatterns = [
    path("google/start/", GoogleOAuthStartView.as_view(), name="public-google-start"),
    path("google/callback/", GoogleOAuthCallbackView.as_view(), name="public-google-callback"),
    path(
        "google/handoff/exchange/",
        GoogleOAuthHandoffExchangeView.as_view(),
        name="public-google-handoff-exchange",
    ),
    path("meta-auth/start/", MetaOAuthStartView.as_view(), name="public-meta-auth-start"),
    path(
        "meta-auth/callback/",
        MetaOAuthCallbackView.as_view(),
        name="public-meta-auth-callback",
    ),
    path(
        "meta-auth/handoff/exchange/",
        MetaOAuthHandoffExchangeView.as_view(),
        name="public-meta-auth-handoff-exchange",
    ),
    path(
        "meta-auth/data-deletion/",
        MetaDataDeletionView.as_view(),
        name="public-meta-data-deletion",
    ),
    path("meta/callback/", MetaChannelOAuthCallbackView.as_view(), name="public-meta-callback"),
    path("threads/callback/", ThreadsOAuthCallbackView.as_view(), name="public-threads-callback"),
    path("webhooks/meta/", MetaWebhookView.as_view(), name="meta-webhook"),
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
