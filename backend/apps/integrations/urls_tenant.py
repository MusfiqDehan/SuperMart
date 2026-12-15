"""Tenant-schema URLs for third-party integrations, OAuth start/callback, and courier dispatch."""

from django.urls import path

from apps.integrations.views.meta_studio import (
    MetaAutoRepliesView,
    MetaAutoReplyDetailView,
    MetaChannelConnectView,
    MetaChannelDisconnectView,
    MetaChannelOAuthAccountsView,
    MetaChannelOAuthStartView,
    MetaChannelPreviewView,
    MetaChannelProfileView,
    MetaCommentModerateView,
    MetaCommentReplyView,
    MetaCommentsView,
    MetaInboxMessagesView,
    MetaInboxThreadDetailView,
    MetaInboxThreadsView,
    MetaPostDetailView,
    MetaPostsView,
    MetaProductSharePreviewView,
    MetaScheduledPublishNowView,
    MetaStudioOverviewView,
    WhatsAppCampaignSendView,
    WhatsAppCampaignsView,
    WhatsAppTemplatesSyncView,
    WhatsAppTemplatesView,
)
from apps.integrations.views.public import (
    BkashMerchantCallbackView,
    GoogleOAuthCallbackView,
    GoogleOAuthHandoffExchangeView,
    GoogleOAuthStartView,
    MetaChannelOAuthCallbackView,
    MetaOAuthCallbackView,
    MetaOAuthHandoffExchangeView,
    MetaOAuthStartView,
    StripeCallbackView,
    ThreadsOAuthCallbackView,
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
    # Public OAuth & payment callbacks reachable on tenant hosts
    path("google/start/", GoogleOAuthStartView.as_view(), name="tenant-google-start"),
    path("google/callback/", GoogleOAuthCallbackView.as_view(), name="tenant-google-callback"),
    path(
        "google/handoff/exchange/",
        GoogleOAuthHandoffExchangeView.as_view(),
        name="tenant-google-handoff-exchange",
    ),
    path("meta-auth/start/", MetaOAuthStartView.as_view(), name="tenant-meta-auth-start"),
    path(
        "meta-auth/callback/",
        MetaOAuthCallbackView.as_view(),
        name="tenant-meta-auth-callback",
    ),
    path(
        "meta-auth/handoff/exchange/",
        MetaOAuthHandoffExchangeView.as_view(),
        name="tenant-meta-auth-handoff-exchange",
    ),
    path("meta/callback/", MetaChannelOAuthCallbackView.as_view(), name="tenant-meta-callback"),
    path("threads/callback/", ThreadsOAuthCallbackView.as_view(), name="tenant-threads-callback"),
    path("bkash/callback/", BkashMerchantCallbackView.as_view(), name="tenant-bkash-callback"),
    path("stripe/callback/", StripeCallbackView.as_view(), name="tenant-stripe-callback"),
    # Unified Meta Studio (Facebook Page, Instagram, Threads, WhatsApp)
    path("meta/overview/", MetaStudioOverviewView.as_view(), name="meta-studio-overview"),
    path(
        "meta/product-share/<uuid:product_id>/",
        MetaProductSharePreviewView.as_view(),
        name="meta-product-share",
    ),
    path("meta/posts/", MetaPostsView.as_view(), name="meta-posts"),
    path("meta/posts/<str:post_id>/", MetaPostDetailView.as_view(), name="meta-post-detail"),
    path(
        "meta/scheduled/<uuid:pk>/publish-now/",
        MetaScheduledPublishNowView.as_view(),
        name="meta-scheduled-publish-now",
    ),
    path("meta/inbox/threads/", MetaInboxThreadsView.as_view(), name="meta-inbox-threads"),
    path(
        "meta/inbox/threads/<uuid:pk>/",
        MetaInboxThreadDetailView.as_view(),
        name="meta-inbox-thread-detail",
    ),
    path(
        "meta/inbox/threads/<uuid:pk>/messages/",
        MetaInboxMessagesView.as_view(),
        name="meta-inbox-messages",
    ),
    path("meta/auto-replies/", MetaAutoRepliesView.as_view(), name="meta-auto-replies"),
    path(
        "meta/auto-replies/<uuid:pk>/",
        MetaAutoReplyDetailView.as_view(),
        name="meta-auto-reply-detail",
    ),
    path(
        "meta/whatsapp/templates/",
        WhatsAppTemplatesView.as_view(),
        name="meta-whatsapp-templates",
    ),
    path(
        "meta/whatsapp/templates/sync/",
        WhatsAppTemplatesSyncView.as_view(),
        name="meta-whatsapp-templates-sync",
    ),
    path(
        "meta/whatsapp/campaigns/",
        WhatsAppCampaignsView.as_view(),
        name="meta-whatsapp-campaigns",
    ),
    path(
        "meta/whatsapp/campaigns/<uuid:pk>/send/",
        WhatsAppCampaignSendView.as_view(),
        name="meta-whatsapp-campaign-send",
    ),
    path(
        "meta/<slug:channel>/oauth/start/",
        MetaChannelOAuthStartView.as_view(),
        name="meta-channel-oauth-start",
    ),
    path(
        "meta/<slug:channel>/oauth/accounts/",
        MetaChannelOAuthAccountsView.as_view(),
        name="meta-channel-oauth-accounts",
    ),
    path(
        "meta/<slug:channel>/connect/",
        MetaChannelConnectView.as_view(),
        name="meta-channel-connect",
    ),
    path(
        "meta/<slug:channel>/disconnect/",
        MetaChannelDisconnectView.as_view(),
        name="meta-channel-disconnect",
    ),
    path(
        "meta/<slug:channel>/preview/",
        MetaChannelPreviewView.as_view(),
        name="meta-channel-preview",
    ),
    path(
        "meta/<slug:channel>/profile/",
        MetaChannelProfileView.as_view(),
        name="meta-channel-profile",
    ),
    path(
        "meta/<slug:channel>/posts/<str:post_id>/comments/",
        MetaCommentsView.as_view(),
        name="meta-channel-comments",
    ),
    path(
        "meta/<slug:channel>/comments/<str:comment_id>/reply/",
        MetaCommentReplyView.as_view(),
        name="meta-channel-comment-reply",
    ),
    path(
        "meta/<slug:channel>/comments/<str:comment_id>/",
        MetaCommentModerateView.as_view(),
        name="meta-channel-comment-moderate",
    ),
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
