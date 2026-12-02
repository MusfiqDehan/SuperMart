from apps.tenancy.views.auth import (
    ChangePasswordView,
    LogoutView,
    MeView,
    TenantAuthenticationView,
    TokenRefreshView,
)
from apps.tenancy.views.password import (
    InvitationValidationView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    PasswordSetupView,
)
from apps.tenancy.views.landing_settings import (
    TenantLandingHeroView,
    TenantLandingSettingsView,
)
from apps.tenancy.views.platform_admin import CurrentTenantFeaturesView
from apps.tenancy.views.profile_assets import ProfilePictureView
from apps.tenancy.views.public_landing import PublicTenantLandingView
from apps.tenancy.views.register import TenantSelfRegistrationView
from apps.tenancy.views.settings import TenantBrandingView, TenantCompanyLogoView
from apps.tenancy.views.employee_invitation import (
    TenantEmployeeInvitationAcceptView,
    TenantEmployeeInvitationListCreateView,
    TenantEmployeeInvitationRevokeView,
    TenantEmployeeInvitationValidateView,
)
from apps.tenancy.views.tenant_user_management import (
    TenantUserDeactivateView,
    TenantUserDetailView,
    TenantUserRolesView,
)

from apps.tenancy.views.users import TenantUserListView

__all__ = [
    "ChangePasswordView",
    "CurrentTenantFeaturesView",
    "InvitationValidationView",
    "LogoutView",
    "MeView",
    "PasswordResetConfirmView",
    "PasswordResetRequestView",
    "PasswordSetupView",
    "ProfilePictureView",
    "PublicTenantLandingView",
    "TenantBrandingView",
    "TenantCompanyLogoView",
    "TenantLandingHeroView",
    "TenantLandingSettingsView",
    "TenantEmployeeInvitationAcceptView",
    "TenantEmployeeInvitationListCreateView",
    "TenantEmployeeInvitationRevokeView",
    "TenantEmployeeInvitationValidateView",
    "TenantAuthenticationView",
    "TenantSelfRegistrationView",
    "TenantUserDeactivateView",
    "TenantUserDetailView",
    "TenantUserListView",
    "TenantUserRolesView",
    "TokenRefreshView",
]
