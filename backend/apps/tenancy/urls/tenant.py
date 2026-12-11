from django.urls import path

from apps.tenancy.views import (
    ChangePasswordView,
    CurrentTenantFeaturesView,
    MeView,
    ProfilePictureView,
    PublicTenantLandingView,
    PublicTenantResolveView,
    TenantBrandingView,
    TenantCompanyLogoView,
    TenantDomainDeleteView,
    TenantDomainListCreateView,
    TenantDomainSetPrimaryView,
    TenantDomainVerifyView,
    TenantEmployeeInvitationListCreateView,
    TenantEmployeeInvitationRevokeView,
    TenantLandingHeroView,
    TenantLandingSettingsView,
    TenantUserDeactivateView,
    TenantUserDetailView,
    TenantUserListView,
    TenantUserReactivateView,
    TenantUserRolesView,
)

app_name = "tenancy"

urlpatterns = [
    path("public/resolve/", PublicTenantResolveView.as_view(), name="public-resolve"),
    path("public/landing/", PublicTenantLandingView.as_view(), name="public-landing"),
    path("me/", MeView.as_view(), name="tenant-me"),
    path(
        "me/profile-picture/",
        ProfilePictureView.as_view(),
        name="tenant-profile-picture",
    ),
    path(
        "me/features/",
        CurrentTenantFeaturesView.as_view(),
        name="current-tenant-features",
    ),
    path("password/change/", ChangePasswordView.as_view(), name="password-change"),
    path("users/", TenantUserListView.as_view(), name="tenant-user-list"),
    path(
        "users/<uuid:user_id>/",
        TenantUserDetailView.as_view(),
        name="tenant-user-detail",
    ),
    path(
        "users/<uuid:user_id>/roles/",
        TenantUserRolesView.as_view(),
        name="tenant-user-roles",
    ),
    path(
        "users/<uuid:user_id>/deactivate/",
        TenantUserDeactivateView.as_view(),
        name="tenant-user-deactivate",
    ),
    path(
        "users/<uuid:user_id>/reactivate/",
        TenantUserReactivateView.as_view(),
        name="tenant-user-reactivate",
    ),
    path("domains/", TenantDomainListCreateView.as_view(), name="tenant-domain-list"),
    path(
        "domains/<uuid:domain_id>/",
        TenantDomainDeleteView.as_view(),
        name="tenant-domain-delete",
    ),
    path(
        "domains/<uuid:domain_id>/verify/",
        TenantDomainVerifyView.as_view(),
        name="tenant-domain-verify",
    ),
    path(
        "domains/<uuid:domain_id>/set-primary/",
        TenantDomainSetPrimaryView.as_view(),
        name="tenant-domain-set-primary",
    ),
    path(
        "invitations/",
        TenantEmployeeInvitationListCreateView.as_view(),
        name="tenant-employee-invitation-list",
    ),
    path(
        "invitations/<uuid:invitation_id>/",
        TenantEmployeeInvitationRevokeView.as_view(),
        name="tenant-employee-invitation-revoke",
    ),
    path(
        "settings/branding/",
        TenantBrandingView.as_view(),
        name="tenant-branding",
    ),
    path(
        "settings/branding/logo/",
        TenantCompanyLogoView.as_view(),
        name="tenant-company-logo",
    ),
    path(
        "settings/landing/",
        TenantLandingSettingsView.as_view(),
        name="tenant-landing-settings",
    ),
    path(
        "settings/landing/hero/",
        TenantLandingHeroView.as_view(),
        name="tenant-landing-hero",
    ),
]
