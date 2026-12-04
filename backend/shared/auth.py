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

CSRF_GUARD_HEADER = "X-Requested-With"
CSRF_GUARD_VALUE = "XMLHttpRequest"


def _cookie_security_kwargs() -> dict:
    debug = getattr(settings, "DEBUG", False)
    return {
        "secure": not debug,
        "httponly": True,
        "samesite": "Lax",
    }


def set_auth_cookies(response, *, access: str, refresh: str) -> None:
    jwt_settings = getattr(settings, "SIMPLE_JWT", {})
    access_max_age = int(
        getattr(jwt_settings, "ACCESS_TOKEN_LIFETIME", timedelta(hours=2)).total_seconds()
    )
    refresh_max_age = int(
        getattr(jwt_settings, "REFRESH_TOKEN_LIFETIME", timedelta(days=7)).total_seconds()
    )
    kwargs = _cookie_security_kwargs()
    response.set_cookie(ACCESS_COOKIE, access, max_age=access_max_age, path="/", **kwargs)
    response.set_cookie(REFRESH_COOKIE, refresh, max_age=refresh_max_age, path="/", **kwargs)


def clear_auth_cookies(response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(REFRESH_COOKIE, path="/")


def request_has_csrf_guard(request) -> bool:
    return request.headers.get(CSRF_GUARD_HEADER) == CSRF_GUARD_VALUE


def get_refresh_token_from_request(request) -> str:
    """Refresh token from the JSON body (desktop) or the httpOnly cookie (web)."""
    body_value = ""
    if isinstance(getattr(request, "data", None), dict):
        body_value = str(request.data.get("refresh") or "")
    return body_value or str(request.COOKIES.get(REFRESH_COOKIE) or "")
