"""Google OAuth 2.0 (PKCE + multi-tenant apex handoff & BYO support)."""

from __future__ import annotations

import base64
import hashlib
import secrets
import urllib.parse
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, schema_context

from apps.integrations.registry import SLUG_GOOGLE_OAUTH
from apps.integrations.services.gating import (
    get_platform_config,
    is_platform_plugin_ready,
    is_plugin_runtime_ready,
)
from apps.integrations.services.http_client import http_request_json

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
GOOGLE_OIDC_DISCOVERY = "https://accounts.google.com/.well-known/openid-configuration"

PORTAL_STOREFRONT = "storefront"
PORTAL_TENANT_STAFF = "tenant_staff"
PORTAL_PLATFORM = "platform"

OAUTH_STATE_PREFIX = "supermart:google_oauth:state:"
OAUTH_HANDOFF_PREFIX = "supermart:google_oauth:handoff:"
OAUTH_STATE_TTL = 600  # 10 minutes
OAUTH_HANDOFF_TTL = 60  # 60 seconds single-use


def _pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return verifier, challenge


def _platform_callback_url(request=None) -> str:
    base = (
        getattr(settings, "PUBLIC_FRONTEND_URL", "").strip()
        or getattr(settings, "FRONTEND_BASE_URL", "").strip()
        or getattr(settings, "BACKEND_BASE_URL", "http://localhost:3002").strip()
    ).rstrip("/")
    if not base and request is not None:
        base = request.build_absolute_uri("/").rstrip("/")
    return f"{base}/api/v1/integrations/google/callback/"


def _tenant_callback_url(request) -> str:
    scheme = "https" if request.is_secure() else "http"
    host = request.get_host()
    return f"{scheme}://{host}/api/v1/integrations/google/callback/"


def get_google_callback_url_for_display(*, request=None, is_platform: bool = True) -> str:
    if is_platform or request is None:
        return _platform_callback_url(request)
    return _tenant_callback_url(request)


def is_google_login_available(
    *,
    portal: str,
    tenant=None,
) -> bool:
    """Return True iff Google OAuth is entitled, active, configured, and enabled for `portal`."""
    if portal == PORTAL_PLATFORM:
        ready, cfg = is_platform_plugin_ready(SLUG_GOOGLE_OAUTH)
        if not ready or cfg is None:
            return False
        pub = cfg.public_config or {}
        return bool(pub.get("allow_platform_login", False))

    ready, cfg = is_plugin_runtime_ready(tenant, SLUG_GOOGLE_OAUTH)
    if not ready or cfg is None:
        return False
    pub = cfg.public_config or {}
    if portal == PORTAL_STOREFRONT:
        return bool(pub.get("allow_storefront_login", True))
    if portal == PORTAL_TENANT_STAFF:
        return bool(pub.get("allow_staff_login", True))
    return False


def _resolve_oauth_credentials(
    *,
    portal: str,
    tenant=None,
    request=None,
) -> tuple[str, str, str, str]:
    """Return (client_id, client_secret, redirect_uri, credential_mode)."""
    if portal == PORTAL_PLATFORM:
        ready, pcfg = is_platform_plugin_ready(SLUG_GOOGLE_OAUTH)
        if not ready or pcfg is None or not (pcfg.public_config or {}).get("allow_platform_login"):
            raise ValueError("Google login is not enabled for Platform Admin.")
        return (
            str((pcfg.public_config or {}).get("client_id", "")).strip(),
            pcfg.get_secrets().get("client_secret", ""),
            _platform_callback_url(request),
            "platform",
        )

    ready, tcfg = is_plugin_runtime_ready(tenant, SLUG_GOOGLE_OAUTH)
    if not ready or tcfg is None:
        raise ValueError("Google OAuth is not enabled for this store.")
    pub = tcfg.public_config or {}
    if portal == PORTAL_STOREFRONT and not pub.get("allow_storefront_login", True):
        raise ValueError("Google login is disabled for storefront customers.")
    if portal == PORTAL_TENANT_STAFF and not pub.get("allow_staff_login", True):
        raise ValueError("Google login is disabled for tenant staff.")

    if pub.get("use_platform_credentials", True):
        p_ready, pcfg = is_platform_plugin_ready(SLUG_GOOGLE_OAUTH)
        if not p_ready or pcfg is None:
            raise ValueError("Platform Google OAuth credentials are not configured.")
        return (
            str((pcfg.public_config or {}).get("client_id", "")).strip(),
            pcfg.get_secrets().get("client_secret", ""),
            _platform_callback_url(request),
            "platform",
        )

    return (
        str(pub.get("client_id", "")).strip(),
        tcfg.get_secrets().get("client_secret", ""),
        _tenant_callback_url(request),
        "tenant",
    )


def build_google_authorize_url(
    *,
    request,
    portal: str,
    tenant=None,
    next_path: str = "",
) -> str:
    """Create PKCE + Redis state and return the Google OAuth authorization redirect URL."""
    if portal not in {PORTAL_STOREFRONT, PORTAL_TENANT_STAFF, PORTAL_PLATFORM}:
        raise ValueError("Invalid OAuth portal.")

    client_id, _, redirect_uri, cred_mode = _resolve_oauth_credentials(
        portal=portal, tenant=tenant, request=request
    )
    verifier, challenge = _pkce_pair()
    state = secrets.token_urlsafe(32)

    scheme = "https" if request.is_secure() else "http"
    return_host = request.get_host()
    safe_next = (
        next_path
        if next_path.startswith("/") and not next_path.startswith("//")
        else (
            "/account"
            if portal == PORTAL_STOREFRONT
            else "/dashboard/overview"
            if portal == PORTAL_TENANT_STAFF
            else "/platform/dashboard"
        )
    )

    state_payload = {
        "portal": portal,
        "tenant_schema": tenant.schema_name if tenant is not None else get_public_schema_name(),
        "tenant_id": str(tenant.id) if tenant is not None else "",
        "return_origin": f"{scheme}://{return_host}",
        "next_path": safe_next,
        "code_verifier": verifier,
        "credential_mode": cred_mode,
        "redirect_uri": redirect_uri,
        "cart_token": request.COOKIES.get("supermart_store_cart", ""),
    }
    cache.set(f"{OAUTH_STATE_PREFIX}{state}", state_payload, timeout=OAUTH_STATE_TTL)

    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    return f"{GOOGLE_AUTH_URL}?{urllib.parse.urlencode(params)}"


def complete_google_callback(*, code: str, state: str) -> dict[str, Any]:
    """Consume OAuth state, exchange authorization code, resolve actor, and return handoff info."""
    cache_key = f"{OAUTH_STATE_PREFIX}{state}"
    state_data = cache.get(cache_key)
    cache.delete(cache_key)
    if not isinstance(state_data, dict):
        raise ValueError("OAuth session expired or invalid. Please try again.")

    portal = state_data["portal"]
    tenant_schema = state_data["tenant_schema"]
    cred_mode = state_data["credential_mode"]
    redirect_uri = state_data["redirect_uri"]
    verifier = state_data["code_verifier"]
    return_origin = state_data["return_origin"].rstrip("/")
    next_path = state_data["next_path"]

    # Resolve client_id & client_secret for token exchange
    if cred_mode == "platform":
        pcfg = get_platform_config(SLUG_GOOGLE_OAUTH)
        if pcfg is None:
            raise ValueError("Platform Google OAuth credentials missing.")
        client_id = str((pcfg.public_config or {}).get("client_id", "")).strip()
        client_secret = pcfg.get_secrets().get("client_secret", "")
    else:
        with schema_context(tenant_schema):
            from apps.integrations.models import TenantIntegrationConfig

            tcfg = TenantIntegrationConfig.objects.filter(slug=SLUG_GOOGLE_OAUTH).first()
            if tcfg is None:
                raise ValueError("Tenant Google OAuth credentials missing.")
            client_id = str((tcfg.public_config or {}).get("client_id", "")).strip()
            client_secret = tcfg.get_secrets().get("client_secret", "")

    _, token_resp = http_request_json(
        "POST",
        GOOGLE_TOKEN_URL,
        form_body={
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
            "code_verifier": verifier,
        },
        timeout=20,
    )
    access_token = token_resp.get("access_token")
    if not access_token:
        raise ValueError("Google token exchange did not return an access token.")

    _, profile = http_request_json(
        "GET",
        GOOGLE_USERINFO_URL,
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=15,
    )
    google_sub = str(profile.get("sub") or "").strip()
    email = str(profile.get("email") or "").strip().lower()
    email_verified = bool(profile.get("email_verified", False))
    full_name = str(profile.get("name") or email.split("@")[0]).strip()

    if not google_sub or not email or not email_verified:
        raise ValueError("Google account must have a verified email address.")

    if portal == PORTAL_PLATFORM:
        return _resolve_platform_google_actor(
            google_sub=google_sub,
            email=email,
            return_origin=return_origin,
            next_path=next_path,
        )

    if portal == PORTAL_TENANT_STAFF:
        return _resolve_tenant_staff_google_actor(
            tenant_schema=tenant_schema,
            google_sub=google_sub,
            email=email,
            return_origin=return_origin,
            next_path=next_path,
        )

    return _resolve_storefront_google_actor(
        tenant_schema=tenant_schema,
        google_sub=google_sub,
        email=email,
        full_name=full_name,
        cart_token=state_data.get("cart_token", ""),
        return_origin=return_origin,
        next_path=next_path,
    )


def _resolve_platform_google_actor(
    *, google_sub: str, email: str, return_origin: str, next_path: str
) -> dict[str, Any]:
    with schema_context(get_public_schema_name()):
        from apps.tenancy.models import PlatformUserRole, User

        user = (
            User.objects.filter(google_sub=google_sub, is_active=True).first()
            or User.objects.filter(email__iexact=email, is_active=True).first()
        )
        if user is None or not PlatformUserRole.objects.filter(user=user).exists():
            raise ValueError(
                "No active platform operator account matches this Google email."
            )
        if not user.google_sub:
            user.google_sub = google_sub
            user.email_verified = True
            user.save(update_fields=["google_sub", "email_verified", "updated_at"])
        handoff_code = _mint_handoff(
            {
                "portal": PORTAL_PLATFORM,
                "tenant_schema": get_public_schema_name(),
                "user_id": str(user.id),
            }
        )
    return {
        "redirect_url": (
            f"{return_origin}/auth-handoff?code={urllib.parse.quote(handoff_code)}"
            f"&source=google&portal={PORTAL_PLATFORM}&next={urllib.parse.quote(next_path)}"
        ),
        "handoff_code": handoff_code,
        "portal": PORTAL_PLATFORM,
    }


def _resolve_tenant_staff_google_actor(
    *,
    tenant_schema: str,
    google_sub: str,
    email: str,
    return_origin: str,
    next_path: str,
) -> dict[str, Any]:
    with schema_context(tenant_schema):
        from apps.tenancy.models import User

        user = (
            User.objects.filter(google_sub=google_sub, is_active=True).first()
            or User.objects.filter(email__iexact=email, is_active=True).first()
        )
        if user is None:
            raise ValueError(
                "No active staff account exists for this Google email in this workspace."
            )
        if not user.google_sub:
            user.google_sub = google_sub
            user.email_verified = True
            user.save(update_fields=["google_sub", "email_verified", "updated_at"])
        handoff_code = _mint_handoff(
            {
                "portal": PORTAL_TENANT_STAFF,
                "tenant_schema": tenant_schema,
                "user_id": str(user.id),
            }
        )
    return {
        "redirect_url": (
            f"{return_origin}/auth-handoff?code={urllib.parse.quote(handoff_code)}"
            f"&source=google&portal={PORTAL_TENANT_STAFF}&next={urllib.parse.quote(next_path)}"
        ),
        "handoff_code": handoff_code,
        "portal": PORTAL_TENANT_STAFF,
    }


def _resolve_storefront_google_actor(
    *,
    tenant_schema: str,
    google_sub: str,
    email: str,
    full_name: str,
    cart_token: str,
    return_origin: str,
    next_path: str,
) -> dict[str, Any]:
    with schema_context(tenant_schema):
        from django.contrib.auth.hashers import make_password

        from apps.ecommerce.models import CustomerAccount
        from apps.ecommerce.services.cart import merge_guest_cart_into_account
        from apps.inventory.models import Customer

        account = (
            CustomerAccount.objects.filter(google_sub=google_sub).first()
            or CustomerAccount.objects.filter(email__iexact=email).first()
        )
        if account is None:
            customer = Customer.objects.create(name=full_name or email, email=email)
            account = CustomerAccount.objects.create(
                customer=customer,
                email=email,
                google_sub=google_sub,
                password_hash=make_password(None),
                is_verified=True,
            )
        else:
            if not account.is_active:
                raise ValueError("Your customer account is inactive.")
            updates = []
            if not account.google_sub:
                account.google_sub = google_sub
                updates.append("google_sub")
            if not account.is_verified:
                account.is_verified = True
                updates.append("is_verified")
            if updates:
                updates.append("updated_at")
                account.save(update_fields=updates)

        if cart_token:
            try:
                merge_guest_cart_into_account(cart_token, account)
            except Exception:
                pass

        handoff_code = _mint_handoff(
            {
                "portal": PORTAL_STOREFRONT,
                "tenant_schema": tenant_schema,
                "account_id": str(account.id),
            }
        )
    return {
        "redirect_url": (
            f"{return_origin}/auth-handoff?code={urllib.parse.quote(handoff_code)}"
            f"&source=google&portal={PORTAL_STOREFRONT}&next={urllib.parse.quote(next_path)}"
        ),
        "handoff_code": handoff_code,
        "portal": PORTAL_STOREFRONT,
    }


def _mint_handoff(payload: dict[str, Any]) -> str:
    code = secrets.token_urlsafe(32)
    cache.set(f"{OAUTH_HANDOFF_PREFIX}{code}", payload, timeout=OAUTH_HANDOFF_TTL)
    return code


def consume_google_handoff(code: str) -> dict[str, Any] | None:
    if not code:
        return None
    key = f"{OAUTH_HANDOFF_PREFIX}{code}"
    payload = cache.get(key)
    cache.delete(key)
    return payload if isinstance(payload, dict) else None


def test_google_oauth_config(
    *,
    public_config: dict[str, Any],
    secrets_dict: dict[str, str],
    is_platform: bool,
) -> dict[str, Any]:
    """Validate credentials syntax and verify Google OIDC discovery endpoint reachability."""
    use_platform = not is_platform and bool(public_config.get("use_platform_credentials", True))
    if use_platform:
        p_ready, pcfg = is_platform_plugin_ready(SLUG_GOOGLE_OAUTH)
        if not p_ready or pcfg is None:
            raise ValueError(
                "Platform-managed Google OAuth credentials are not yet configured by Platform Admin."
            )
        client_id = str((pcfg.public_config or {}).get("client_id", "")).strip()
        client_secret = pcfg.get_secrets().get("client_secret", "")
    else:
        client_id = str(public_config.get("client_id", "")).strip()
        client_secret = str(secrets_dict.get("client_secret", "")).strip()

    if not client_id or ".apps.googleusercontent.com" not in client_id:
        raise ValueError(
            "Invalid Google Client ID format (expected '*.apps.googleusercontent.com')."
        )
    if not client_secret:
        raise ValueError("Google Client Secret is required.")

    _, discovery = http_request_json("GET", GOOGLE_OIDC_DISCOVERY, timeout=10)
    if discovery.get("issuer") != "https://accounts.google.com":
        raise ValueError("Unexpected response from Google OIDC discovery endpoint.")

    mode_label = "Platform-managed app" if use_platform else "Custom OAuth app"
    return {
        "ok": True,
        "message": f"Google OAuth verified ({mode_label}; OIDC discovery reachable).",
        "checked_at": timezone.now().isoformat(),
    }
