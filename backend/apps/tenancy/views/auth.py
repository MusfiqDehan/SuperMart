from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.tenancy.openapi import (
    TENANT_TENANCY_TAG,
    envelope_responses,
    public_post_schema,
)
from apps.tenancy.serializers import (
    ChangePasswordSerializer,
    TenantAuthSerializer,
    TokenRefreshSerializer,
    UserProfileSerializer,
)
from apps.tenancy.services import AuthService, PasswordService, TenantAuditService
from django.db.utils import ProgrammingError
from drf_spectacular.utils import OpenApiResponse, extend_schema
from shared.auth import (
    clear_auth_cookies,
    set_auth_cookies,
)
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.services.asset_attachment import serialize_asset_summary
from shared.views.public import PublicAPIView


@public_post_schema(
    request=TenantAuthSerializer,
    summary="Authenticate a tenant user",
    description=(
        "Authenticates a tenant user on the public schema using email, password, and "
        "tenant domain or subdomain. Returns JWT access and refresh tokens plus tenant "
        "metadata on success. Rate limited to 30 requests per minute."
    ),
    responses=envelope_responses(
        (
            status.HTTP_200_OK,
            "Login successful; returns JWT access and refresh tokens.",
        ),
        (status.HTTP_401_UNAUTHORIZED, "Invalid credentials."),
        (status.HTTP_403_FORBIDDEN, "Tenant access denied."),
    ),
)
class TenantAuthenticationView(PublicAPIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "tenant_auth"

    def post(self, request):
        serializer = TenantAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data
        try:
            tokens = AuthService.login(
                email=payload["email"],
                password=payload["password"],
                domain=payload["domain"],
                subdomain=payload["subdomain"],
                request=request,
            )
        except PermissionError as exc:
            from shared.observability.metrics import record_login_failure

            record_login_failure(portal="tenant")
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        except ValueError as exc:
            from shared.observability.metrics import record_login_failure

            record_login_failure(portal="tenant")
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.INVALID_CREDENTIALS),
                http_status=status.HTTP_401_UNAUTHORIZED,
            )

        TenantAuditService.log(
            request=request,
            action="tenant.auth.login",
            tenant=tokens.tenant,
            target_type="user",
            target_id=tokens.user.id,
            metadata={"email": payload["email"], "domain": tokens.domain},
        )
        eff_primary, eff_secondary = tokens.tenant.get_effective_brand_colors()
        tenant_payload = {
            "id": str(tokens.tenant.id),
            "name": tokens.tenant.name,
            "schema_name": tokens.tenant.schema_name,
            "domain": tokens.domain,
            "primary_color": eff_primary,
            "secondary_color": eff_secondary,
            "uses_platform_branding": bool(tokens.tenant.uses_platform_branding),
        }
        try:
            company_logo = serialize_asset_summary(
                tokens.tenant.get_company_logo_asset()
            )
        except ProgrammingError:
            company_logo = None
        if company_logo is not None:
            tenant_payload["company_logo"] = company_logo
        handoff_code = AuthService.create_handoff_code(
            user_id=str(tokens.user.id),
            tenant_schema=tokens.tenant.schema_name,
            domain=tokens.domain,
        )
        response = success_response(
            data={
                "access": tokens.access,
                "refresh": tokens.refresh,
                "handoff_code": handoff_code,
                "tenant": tenant_payload,
            },
            message="Login successful.",
        )
        # Browser clients keep tokens in httpOnly cookies; the body copy stays
        # for non-browser clients (desktop app).
        set_auth_cookies(response, access=tokens.access, refresh=tokens.refresh)
        return response


class TenantAuthHandoffExchangeView(PublicAPIView):
    """Consume a single-use apex login handoff code and set tenant httpOnly cookies."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "tenant_auth"

    def post(self, request):
        code = str(request.data.get("code") or "").strip()
        try:
            tokens = AuthService.exchange_handoff_code(code)
        except PermissionError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.TENANT_SUSPENDED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.INVALID_CREDENTIALS),
                http_status=status.HTTP_401_UNAUTHORIZED,
            )
        response = success_response(
            data={
                "tenant": {
                    "id": str(tokens.tenant.id),
                    "name": tokens.tenant.name,
                    "schema_name": tokens.tenant.schema_name,
                    "domain": tokens.domain,
                },
                "user": AuthService.serialize_user(tokens.user),
            },
            message="Session established.",
        )
        set_auth_cookies(response, access=tokens.access, refresh=tokens.refresh)
        return response


@public_post_schema(
    request=TokenRefreshSerializer,
    summary="Refresh JWT access token",
    description=(
        "Exchanges a valid refresh token for a new access token pair. No authentication "
        "header is required; supply the refresh token in the request body or rely on "
        "the httpOnly cookie set at login."
    ),
    responses=envelope_responses(
        (status.HTTP_200_OK, "Token refreshed."),
        (status.HTTP_401_UNAUTHORIZED, "Invalid or expired refresh token."),
    ),
)
class TokenRefreshView(PublicAPIView):
    throttle_scope = "tenant_auth_refresh"

    def post(self, request):
        from shared.auth import REFRESH_COOKIE, request_has_csrf_guard

        cookie_token = request.COOKIES.get(REFRESH_COOKIE) or ""
        body_token = str(request.data.get("refresh") or "").strip()
        used_cookie = bool(cookie_token and not body_token)
        if used_cookie and not request_has_csrf_guard(request):
            return error_response(
                message="CSRF guard header required for cookie refresh.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        refresh_token = body_token or cookie_token
        if not refresh_token:
            return error_response(
                message="Refresh token is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            tokens = AuthService.refresh(refresh_token)
        except Exception:
            return error_response(
                message="Invalid or expired refresh token.",
                error_code=str(ErrorCode.TOKEN_EXPIRED),
                http_status=status.HTTP_401_UNAUTHORIZED,
            )
        # Never echo raw JWTs into the JSON body for cookie-authenticated web
        # sessions (keeps httpOnly cookies protected against XSS exfiltration).
        payload = {"refreshed": True} if used_cookie else tokens
        response = success_response(data=payload, message="Token refreshed.")
        set_auth_cookies(response, access=tokens["access"], refresh=tokens["refresh"])
        return response


@extend_schema(
    tags=[TENANT_TENANCY_TAG],
    summary="Log out",
    description=(
        "Blacklists the supplied refresh token (body or httpOnly cookie) and "
        "clears the auth cookies. With BLACKLIST_AFTER_ROTATION enabled, "
        "blacklisted tokens can never be reused."
    ),
    responses=envelope_responses((status.HTTP_200_OK, "Logged out.")),
    auth=[],
)
class LogoutView(PublicAPIView):

    def post(self, request):
        from rest_framework_simplejwt.exceptions import TokenError
        from rest_framework_simplejwt.tokens import RefreshToken
        from shared.auth import REFRESH_COOKIE, request_has_csrf_guard

        cookie_token = request.COOKIES.get(REFRESH_COOKIE) or ""
        body_token = str(request.data.get("refresh") or "").strip()
        if cookie_token and not body_token and not request_has_csrf_guard(request):
            return error_response(
                message="CSRF guard header required for cookie logout.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        refresh_token = body_token or cookie_token
        if refresh_token:
            try:
                RefreshToken(refresh_token).blacklist()
            except TokenError:
                pass
        response = success_response(data={}, message="Logged out.")
        clear_auth_cookies(response)
        return response


@extend_schema(
    tags=[TENANT_TENANCY_TAG],
    summary="Get current tenant user profile",
    description=(
        "Returns the authenticated user's profile within the resolved tenant schema. "
        "Requires a valid JWT bearer token."
    ),
    responses={
        status.HTTP_200_OK: OpenApiResponse(
            description="Authenticated user profile envelope."
        ),
    },
)
class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return success_response(
            data=UserProfileSerializer(request.user).data,
            message="Profile retrieved.",
        )

    def patch(self, request):
        user = request.user
        update_fields = []
        if "full_name" in request.data:
            user.full_name = str(request.data.get("full_name") or "").strip()[:120]
            update_fields.append("full_name")
        if "phone" in request.data:
            phone = request.data.get("phone")
            user.phone = (str(phone).strip()[:30] if phone else None)
            update_fields.append("phone")
        if update_fields:
            update_fields.append("updated_at")
            user.save(update_fields=update_fields)
        return success_response(
            data=UserProfileSerializer(user).data,
            message="Profile updated.",
        )


@extend_schema(
    tags=[TENANT_TENANCY_TAG],
    summary="Change password for the authenticated user",
    description=(
        "Changes the password for the currently authenticated tenant user. Requires the "
        "current password and a validated new password."
    ),
    request=ChangePasswordSerializer,
    responses=envelope_responses(
        (status.HTTP_200_OK, "Password changed successfully."),
        (status.HTTP_400_BAD_REQUEST, "Validation error."),
    ),
)
class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            PasswordService.change_password(
                user=request.user,
                current_password=serializer.validated_data["current_password"],
                new_password=serializer.validated_data["new_password"],
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data={}, message="Password changed successfully.")
