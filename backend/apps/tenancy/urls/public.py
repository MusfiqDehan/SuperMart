from django.urls import path

from apps.tenancy.views import (
    InvitationValidationView,
    LogoutView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    PasswordSetupView,
    PublicContactInquiryView,
    PublicPlatformBrandingView,
    PublicSubdomainCheckView,
    PublicTenantResolveView,
    TenantAuthHandoffExchangeView,
    TenantAuthenticationView,
    TenantEmployeeInvitationAcceptView,
    TenantEmployeeInvitationValidateView,
    TenantSelfRegistrationView,
    TokenRefreshView,
)

app_name = "tenancy"

urlpatterns = [
    path("public/resolve/", PublicTenantResolveView.as_view(), name="public-resolve"),
    path("public/branding/", PublicPlatformBrandingView.as_view(), name="public-branding"),
    path(
        "public/check-subdomain/",
        PublicSubdomainCheckView.as_view(),
        name="public-check-subdomain",
    ),
    path("public/contact/", PublicContactInquiryView.as_view(), name="public-contact"),
    path("register/", TenantSelfRegistrationView.as_view(), name="tenant-register"),
    path("auth/login/", TenantAuthenticationView.as_view(), name="tenant-auth-login"),
    path(
        "auth/handoff/exchange/",
        TenantAuthHandoffExchangeView.as_view(),
        name="tenant-auth-handoff-exchange",
    ),
    path("auth/refresh/", TokenRefreshView.as_view(), name="tenant-auth-refresh"),
    path("auth/logout/", LogoutView.as_view(), name="tenant-auth-logout"),
    path(
        "tokens/validate/",
        InvitationValidationView.as_view(),
        name="tenant-token-validate",
    ),
    path("password/setup/", PasswordSetupView.as_view(), name="tenant-password-setup"),
    path(
        "password/reset/request/",
        PasswordResetRequestView.as_view(),
        name="tenant-password-reset-request",
    ),
    path(
        "password/reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="tenant-password-reset-confirm",
    ),
    path(
        "invitations/validate/",
        TenantEmployeeInvitationValidateView.as_view(),
        name="tenant-employee-invitation-validate",
    ),
    path(
        "invitations/accept/",
        TenantEmployeeInvitationAcceptView.as_view(),
        name="tenant-employee-invitation-accept",
    ),
]
