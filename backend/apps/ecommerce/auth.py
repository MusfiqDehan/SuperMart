import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from apps.ecommerce.models import CustomerAccount, CustomerSession
from apps.inventory.models import Customer

CUSTOMER_SESSION_COOKIE = "supermart_store_session"
CUSTOMER_CART_COOKIE = "supermart_store_cart"
CUSTOMER_CART_HEADER = "X-Store-Cart"
CSRF_GUARD_HEADER = "X-Requested-With"
CSRF_GUARD_VALUE = "XMLHttpRequest"


def _cookie_kwargs() -> dict:
    """Cookie flags for the storefront session/cart cookies.

    The storefront frontend and this API are cross-site by construction, so the
    cookies must be `SameSite=None` to survive the fetch that reads them. The
    cart already had a header-based fallback (`get_cart_token_from_request`);
    the session cookie had none, which made every signed-in storefront request
    come back 401 "Not signed in." — the symptom being "I cannot see my orders".
    """
    return {
        "secure": getattr(settings, "STOREFRONT_COOKIE_SECURE", not settings.DEBUG),
        "httponly": True,
        "samesite": getattr(settings, "STOREFRONT_COOKIE_SAMESITE", "None"),
        "path": "/",
    }


def get_cart_token_from_request(request) -> str | None:
    """Guest cart id:secret from cookie or header.

    Browser storefronts on tenant subdomains call the API cross-site in local
    dev, so SameSite=Lax cookies never stick. The JSON cart_token + header is
    the fallback that still works when cookies are first-party.
    """
    header = (request.headers.get(CUSTOMER_CART_HEADER) or "").strip()
    if header:
        return header
    return request.COOKIES.get(CUSTOMER_CART_COOKIE)


def hash_secret(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def mint_secret() -> str:
    return secrets.token_urlsafe(32)


def set_customer_session_cookie(response, raw_token: str, *, max_age: int) -> None:
    response.set_cookie(
        CUSTOMER_SESSION_COOKIE, raw_token, max_age=max_age, **_cookie_kwargs()
    )


def clear_customer_session_cookie(response) -> None:
    # A delete must repeat the original cookie's attributes (path/domain/
    # samesite/secure) or the browser keeps the original cookie.
    response.delete_cookie(
        CUSTOMER_SESSION_COOKIE,
        path="/",
        samesite=_cookie_kwargs()["samesite"],
        secure=_cookie_kwargs()["secure"],
    )


def set_cart_cookie(response, raw: str) -> None:
    response.set_cookie(
        CUSTOMER_CART_COOKIE, raw, max_age=60 * 60 * 24 * 30, **_cookie_kwargs()
    )


def request_has_csrf_guard(request) -> bool:
    return request.headers.get(CSRF_GUARD_HEADER) == CSRF_GUARD_VALUE


def create_customer_session(account: CustomerAccount, request=None) -> str:
    raw = mint_secret()
    CustomerSession.objects.create(
        account=account,
        token_hash=hash_secret(raw),
        expires_at=timezone.now() + timedelta(days=14),
        user_agent=(request.META.get("HTTP_USER_AGENT", "")[:255] if request else ""),
    )
    account.last_login_at = timezone.now()
    account.save(update_fields=["last_login_at", "updated_at"])
    return raw


def get_account_from_request(request) -> CustomerAccount | None:
    raw = request.COOKIES.get(CUSTOMER_SESSION_COOKIE) or ""
    if not raw:
        return None
    if not request_has_csrf_guard(request):
        return None
    session = (
        CustomerSession.objects.select_related("account")
        .filter(token_hash=hash_secret(raw), expires_at__gt=timezone.now())
        .first()
    )
    return session.account if session else None


class StorefrontCustomerAuthentication(BaseAuthentication):
    """Opaque hashed customer sessions. Never authenticates tenant staff."""

    def authenticate(self, request):
        account = get_account_from_request(request)
        if account is None:
            return None
        if not account.is_active:
            raise AuthenticationFailed("Customer account is inactive.")
        return account, None


def register_customer(*, email: str, password: str, name: str, phone: str = "") -> CustomerAccount:
    email = email.lower().strip()
    if CustomerAccount.objects.filter(email=email).exists():
        raise ValueError("An account with this email already exists.")
    customer = Customer.objects.create(name=name or email, email=email, phone=phone)
    return CustomerAccount.objects.create(
        customer=customer,
        email=email,
        password_hash=make_password(password),
        is_verified=True,
    )


def authenticate_customer(*, email: str, password: str) -> CustomerAccount:
    account = CustomerAccount.objects.filter(email=email.lower().strip()).first()
    if account is None or not check_password(password, account.password_hash):
        raise ValueError("Invalid email or password.")
    return account
