from django.urls import path

from apps.tenancy.views import (
    InvitationValidationView,
    LogoutView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    PasswordSetupView,
    TenantAuthenticationView,
    TenantEmployeeInvitationAcceptView,
    TenantEmployeeInvitationValidateView,
    TenantSelfRegistrationView,
    TokenRefreshView,
)

app_name = "tenancy"

urlpatterns = [
    path("register/", TenantSelfRegistrationView.as_view(), name="tenant-register"),
    path("auth/login/", TenantAuthenticationView.as_view(), name="tenant-auth-login"),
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
