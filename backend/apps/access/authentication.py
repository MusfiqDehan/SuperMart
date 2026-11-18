"""Custom DRF authentication classes for tenant RBAC."""

from datetime import datetime, timedelta, timezone as dt_timezone

from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

from shared.auth import (
    ACCESS_COOKIE,
    CSRF_GUARD_HEADER,
    CSRF_GUARD_VALUE,
)


class PasswordChangeAwareJWTAuthentication(JWTAuthentication):
    """Reject access tokens issued before the user's last password change.

    Without this, a stolen token keeps working for up to ACCESS_TOKEN_LIFETIME
    after a password reset, because JWTs are stateless.
    """

    # SimpleJWT stores ``iat`` as a whole-second Unix timestamp while
    # ``password_set_at`` carries microseconds; without grace a token minted in
    # the same second as a password change would be wrongly rejected.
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
        return user


class CookieAwareJWTAuthentication(PasswordChangeAwareJWTAuthentication):
    """Also accept the access token from the httpOnly cookie.

    The Authorization header always wins (desktop app). Cookie auth is only
    honored when the request carries the custom guard header — browsers can
    only attach that header to same-origin JS calls that passed CORS
    preflight, so cross-site cookie forgery (CSRF) is blocked.
    """

    def authenticate(self, request):
        if self.get_header(request) is None:
            raw_token = request.COOKIES.get(ACCESS_COOKIE)
            if raw_token:
                has_guard = (
                    request.headers.get(CSRF_GUARD_HEADER) == CSRF_GUARD_VALUE
                )
                if not has_guard:
                    return None
                validated_token = self.get_validated_token(raw_token)
                return self.get_user(validated_token), validated_token
        return super().authenticate(request)
