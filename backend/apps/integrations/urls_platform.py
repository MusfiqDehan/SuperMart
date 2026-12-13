"""Platform Admin URLs for third-party integrations."""

from django.urls import path

from apps.integrations.views.platform import (
    PlatformAuthProvidersView,
    PlatformBkashPersonalQrView,
    PlatformIntegrationAccessView,
    PlatformIntegrationConfigView,
    PlatformIntegrationDetailView,
    PlatformIntegrationsListView,
    PlatformIntegrationTestView,
)

urlpatterns = [
    path(
        "auth/providers/",
        PlatformAuthProvidersView.as_view(),
        name="platform-auth-providers",
    ),
    path(
        "integrations/",
        PlatformIntegrationsListView.as_view(),
        name="platform-integrations-list",
    ),
    path(
        "integrations/bkash_personal/qr/",
        PlatformBkashPersonalQrView.as_view(),
        name="platform-bkash-personal-qr",
    ),
    path(
        "integrations/<slug:slug>/",
        PlatformIntegrationDetailView.as_view(),
        name="platform-integration-detail",
    ),
    path(
        "integrations/<slug:slug>/access/",
        PlatformIntegrationAccessView.as_view(),
        name="platform-integration-access",
    ),
    path(
        "integrations/<slug:slug>/config/",
        PlatformIntegrationConfigView.as_view(),
        name="platform-integration-config",
    ),
    path(
        "integrations/<slug:slug>/test/",
        PlatformIntegrationTestView.as_view(),
        name="platform-integration-test",
    ),
]
