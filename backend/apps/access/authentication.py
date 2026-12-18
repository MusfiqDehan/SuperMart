"""Custom DRF authentication classes for tenant RBAC."""

from datetime import datetime, timedelta, timezone as dt_timezone

from django.db import connection
from django_tenants.utils import get_public_schema_name
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

from shared.auth import (
    ACCESS_COOKIE,
    CSRF_GUARD_HEADER,
    CSRF_GUARD_VALUE,
    PLATFORM_ACCESS_COOKIE,
)


class PasswordChangeAwareJWTAuthentication(JWTAuthentication):
    """Reject access tokens issued before the user's last password change,
    and reject tenant tokens when the tenant workspace has been suspended.
    """

    _IAT_GRACE = timedelta(seconds=1)

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        password_set_at = getattr(user, "password_set_at", None)
        iat = validated_token.payload.get("iat")
        if password_set_at and iat is not None:
            try:
                issued_at = datetime.fromtimestamp(int(iat), tz=dt_timezone.utc)
            except (ValueError, TypeError, OSError):
                return user
            if issued_at < password_set_at - self._IAT_GRACE:
                raise AuthenticationFailed(
                    "Token revoked: the password changed after this token was "
                    "issued. Please log in again.",
                    code="token_revoked_by_password_change",
                )
        active_schema = getattr(connection, "schema_name", None)
        public_schema = get_public_schema_name()
        tenant_schema = validated_token.payload.get("tenant_schema")
        is_platform_token = bool(validated_token.payload.get("platform_user"))

        if active_schema and active_schema != public_schema:
            if is_platform_token:
                raise AuthenticationFailed(
                    "Platform tokens cannot authenticate on a tenant workspace.",
                    code="invalid_token_scope",
                )
            if tenant_schema and tenant_schema != active_schema:
                raise AuthenticationFailed(
                    "Token does not match the requested tenant workspace.",
                    code="tenant_mismatch",
                )

        if tenant_schema and tenant_schema != public_schema:
            tenant = getattr(connection, "tenant", None)
            if tenant is not None and hasattr(tenant, "allows_user_entry"):
                if not tenant.allows_user_entry():
                    raise AuthenticationFailed(
                        "Tenant workspace is suspended.",
                        code="tenant_suspended",
                    )
        return user


class CookieAwareJWTAuthentication(PasswordChangeAwareJWTAuthentication):
    """Also accept the access token from the httpOnly cookie.

    The Authorization header always wins (desktop app). Cookie auth is only
    honored when the request carries the custom guard header — browsers can
    only attach that header to same-origin JS calls that passed CORS
    preflight, so cross-site cookie forgery (CSRF) is blocked.
    """

    def _cookie_token_for_request(self, request) -> str | None:
        path = getattr(request, "path", "") or ""
        on_public = getattr(connection, "schema_name", None) == get_public_schema_name()
        if path.startswith("/api/v1/platform-owner/") or (
            on_public and request.COOKIES.get(PLATFORM_ACCESS_COOKIE)
        ):
            return request.COOKIES.get(PLATFORM_ACCESS_COOKIE) or request.COOKIES.get(
                ACCESS_COOKIE
            )
        return request.COOKIES.get(ACCESS_COOKIE) or (
            request.COOKIES.get(PLATFORM_ACCESS_COOKIE) if on_public else None
        )

    def authenticate(self, request):
        if self.get_header(request) is None:
            raw_token = self._cookie_token_for_request(request)
            if raw_token:
                has_guard = (
                    request.headers.get(CSRF_GUARD_HEADER) == CSRF_GUARD_VALUE
                )
                if not has_guard:
                    return None
                validated_token = self.get_validated_token(raw_token)
                return self.get_user(validated_token), validated_token
        return super().authenticate(request)
