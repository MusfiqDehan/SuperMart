"""httpOnly cookie helpers for JWT session tokens.

The browser clients keep their access/refresh tokens in httpOnly cookies so a
successful XSS cannot exfiltrate long-lived credentials from localStorage.
Tokens remain available via the ``Authorization`` header for non-browser
clients (desktop app). Cookie-based authentication is only honored when the
request carries a custom header that browsers can only attach to approved
same-origin JS calls (CORS preflight), which neutralizes classic CSRF.
"""

from datetime import timedelta

from django.conf import settings

ACCESS_COOKIE = "supermart_access"
REFRESH_COOKIE = "supermart_refresh"
PLATFORM_ACCESS_COOKIE = "supermart_platform_access"
PLATFORM_REFRESH_COOKIE = "supermart_platform_refresh"

CSRF_GUARD_HEADER = "X-Requested-With"
CSRF_GUARD_VALUE = "XMLHttpRequest"


def _cookie_security_kwargs() -> dict:
    debug = getattr(settings, "DEBUG", False)
    return {
        "secure": not debug,
        "httponly": True,
        "samesite": "Lax",
    }


def _jwt_cookie_max_ages() -> tuple[int, int]:
    jwt_settings = getattr(settings, "SIMPLE_JWT", {})
    access_lifetime = (
        jwt_settings.get("ACCESS_TOKEN_LIFETIME")
        if isinstance(jwt_settings, dict)
        else getattr(jwt_settings, "ACCESS_TOKEN_LIFETIME", None)
    ) or timedelta(hours=2)
    refresh_lifetime = (
        jwt_settings.get("REFRESH_TOKEN_LIFETIME")
        if isinstance(jwt_settings, dict)
        else getattr(jwt_settings, "REFRESH_TOKEN_LIFETIME", None)
    ) or timedelta(days=7)
    return int(access_lifetime.total_seconds()), int(refresh_lifetime.total_seconds())


def set_auth_cookies(response, *, access: str, refresh: str) -> None:
    access_max_age, refresh_max_age = _jwt_cookie_max_ages()
    kwargs = _cookie_security_kwargs()
    response.set_cookie(ACCESS_COOKIE, access, max_age=access_max_age, path="/", **kwargs)
    response.set_cookie(REFRESH_COOKIE, refresh, max_age=refresh_max_age, path="/", **kwargs)


def clear_auth_cookies(response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(REFRESH_COOKIE, path="/")


def set_platform_auth_cookies(response, *, access: str, refresh: str) -> None:
    access_max_age, refresh_max_age = _jwt_cookie_max_ages()
    kwargs = _cookie_security_kwargs()
    response.set_cookie(
        PLATFORM_ACCESS_COOKIE, access, max_age=access_max_age, path="/", **kwargs
    )
    response.set_cookie(
        PLATFORM_REFRESH_COOKIE, refresh, max_age=refresh_max_age, path="/", **kwargs
    )


def clear_platform_auth_cookies(response) -> None:
    response.delete_cookie(PLATFORM_ACCESS_COOKIE, path="/")
    response.delete_cookie(PLATFORM_REFRESH_COOKIE, path="/")


def request_has_csrf_guard(request) -> bool:
    return request.headers.get(CSRF_GUARD_HEADER) == CSRF_GUARD_VALUE


def get_refresh_token_from_request(request) -> str:
    """Refresh token from the JSON body (desktop) or the httpOnly cookie (web)."""
    body_value = ""
    if isinstance(getattr(request, "data", None), dict):
        body_value = str(request.data.get("refresh") or "")
    return body_value or str(request.COOKIES.get(REFRESH_COOKIE) or "")


def get_platform_refresh_token_from_request(request) -> str:
    """Platform refresh token from JSON body or platform httpOnly cookie."""
    body_value = ""
    if isinstance(getattr(request, "data", None), dict):
        body_value = str(request.data.get("refresh") or "")
    return body_value or str(request.COOKIES.get(PLATFORM_REFRESH_COOKIE) or "")
