"""'Login with Facebook / Meta' OAuth 2.0 (multi-tenant apex handoff + BYO + Data Deletion)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import urllib.parse
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, schema_context

from apps.integrations.registry import SLUG_META_OAUTH
from apps.integrations.services.gating import (
    get_platform_config,
    is_plugin_runtime_ready,
    resolve_meta_app_credentials,
)
from apps.integrations.services.meta.client import (
    META_OAUTH_DIALOG_BASE,
    get_public_frontend_base,
    meta_graph_request,
)

PORTAL_STOREFRONT = "storefront"
PORTAL_TENANT_STAFF = "tenant_staff"
PORTAL_PLATFORM = "platform"

META_OAUTH_STATE_PREFIX = "supermart:meta_oauth:state:"
META_OAUTH_HANDOFF_PREFIX = "supermart:meta_oauth:handoff:"
META_OAUTH_STATE_TTL = 600  # 10 minutes
META_OAUTH_HANDOFF_TTL = 60  # 60 seconds single-use


def _platform_callback_url(request=None) -> str:
    return f"{get_public_frontend_base(request)}/api/v1/integrations/meta-auth/callback/"


def _tenant_callback_url(request) -> str:
    scheme = "https" if request.is_secure() else "http"
    host = request.get_host()
    return f"{scheme}://{host}/api/v1/integrations/meta-auth/callback/"


def get_meta_login_callback_url_for_display(*, request=None, is_platform: bool = True) -> str:
    if is_platform or request is None:
        return _platform_callback_url(request)
    return _tenant_callback_url(request)


def get_meta_data_deletion_url_for_display(*, request=None) -> str:
    return f"{get_public_frontend_base(request)}/api/v1/integrations/meta-auth/data-deletion/"


def is_meta_login_available(*, portal: str, tenant=None) -> bool:
    """Return True iff Meta Login is entitled, configured, active, and enabled for `portal`."""
    if portal == PORTAL_PLATFORM:
        pcfg = get_platform_config(SLUG_META_OAUTH)
        if pcfg is None or not pcfg.is_enabled:
            return False
        pub = pcfg.public_config or {}
        if not pub.get("allow_platform_login", False):
            return False
        creds = resolve_meta_app_credentials(SLUG_META_OAUTH)
        return bool(creds["app_id"] and creds["app_secret"])

    ready, cfg = is_plugin_runtime_ready(tenant, SLUG_META_OAUTH)
    if not ready or cfg is None:
        return False
    pub = cfg.public_config or {}
    if portal == PORTAL_STOREFRONT:
        return bool(pub.get("allow_storefront_login", True))
    if portal == PORTAL_TENANT_STAFF:
        return bool(pub.get("allow_staff_login", True))
    return False


def _resolve_meta_login_credentials(
    *, portal: str, tenant=None, request=None
) -> tuple[str, str, str, str, str]:
    """Return (app_id, app_secret, redirect_uri, graph_version, credential_mode)."""
    creds = resolve_meta_app_credentials(SLUG_META_OAUTH)
    version = creds["graph_api_version"] or "v21.0"

    if portal == PORTAL_PLATFORM:
        if not is_meta_login_available(portal=PORTAL_PLATFORM):
            raise ValueError("Facebook / Meta login is not enabled for Platform Admin.")
        return (
            creds["app_id"],
            creds["app_secret"],
            _platform_callback_url(request),
            version,
            "platform",
        )

    ready, tcfg = is_plugin_runtime_ready(tenant, SLUG_META_OAUTH)
    if not ready or tcfg is None:
        raise ValueError("Facebook / Meta login is not enabled for this workspace.")
    tpub = tcfg.public_config or {}
    if portal == PORTAL_STOREFRONT and not tpub.get("allow_storefront_login", True):
        raise ValueError("Facebook login is disabled for storefront customers.")
    if portal == PORTAL_TENANT_STAFF and not tpub.get("allow_staff_login", True):
        raise ValueError("Facebook login is disabled for tenant staff.")

    if tpub.get("use_platform_credentials", True):
        if not creds["is_enabled"] or not creds["app_id"] or not creds["app_secret"]:
            raise ValueError("Platform Meta App credentials are not configured yet.")
        return (
            creds["app_id"],
            creds["app_secret"],
            _platform_callback_url(request),
            version,
            "platform",
        )

    tsec = tcfg.get_secrets()
    app_id = str(tpub.get("app_id", "")).strip()
    app_secret = str(tsec.get("app_secret", "")).strip()
    if not app_id or not app_secret:
        raise ValueError("Custom Meta App ID and App Secret are incomplete.")
    return app_id, app_secret, _tenant_callback_url(request), version, "tenant_byo"


def build_meta_login_authorize_url(
    *, request, portal: str, tenant=None, next_path: str = ""
) -> str:
    """Create CSRF state in Redis and return the Facebook Login dialog URL."""
    if portal not in (PORTAL_STOREFRONT, PORTAL_TENANT_STAFF, PORTAL_PLATFORM):
        raise ValueError("Unsupported login portal.")
    app_id, _secret, redirect_uri, version, cred_mode = _resolve_meta_login_credentials(
        portal=portal, tenant=tenant, request=request
    )
    state = secrets.token_urlsafe(32)
    scheme = "https" if request.is_secure() else "http"
    target_origin = f"{scheme}://{request.get_host()}"

    safe_next = (next_path or "").strip()
    if not (safe_next.startswith("/") and not safe_next.startswith("//")):
        safe_next = (
            "/account"
            if portal == PORTAL_STOREFRONT
            else "/platform/dashboard"
            if portal == PORTAL_PLATFORM
            else "/dashboard/overview"
        )

    cache.set(
        f"{META_OAUTH_STATE_PREFIX}{state}",
        {
            "portal": portal,
            "tenant_id": str(tenant.id) if tenant is not None else "",
            "tenant_schema": tenant.schema_name if tenant is not None else get_public_schema_name(),
            "target_origin": target_origin,
            "redirect_uri": redirect_uri,
            "credential_mode": cred_mode,
            "graph_version": version,
            "next_path": safe_next,
        },
        timeout=META_OAUTH_STATE_TTL,
    )

    params = urllib.parse.urlencode(
        {
            "client_id": app_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "public_profile,email",
            "state": state,
        }
    )
    return f"{META_OAUTH_DIALOG_BASE}/{version}/dialog/oauth?{params}"


def _exchange_code_for_meta_profile(
    *, code: str, app_id: str, app_secret: str, redirect_uri: str, version: str
) -> dict[str, Any]:
    token_data = meta_graph_request(
        "GET",
        "oauth/access_token",
        version=version,
        query={
            "client_id": app_id,
            "client_secret": app_secret,
            "redirect_uri": redirect_uri,
            "code": code,
        },
    )
    access_token = str(token_data.get("access_token") or "").strip()
    if not access_token:
        raise ValueError("Meta OAuth token exchange did not return an access token.")
    profile = meta_graph_request(
        "GET",
        "me",
        access_token=access_token,
        version=version,
        query={"fields": "id,name,email,picture.type(large){url}"},
    )
    meta_id = str(profile.get("id") or "").strip()
    if not meta_id:
        raise ValueError("Facebook profile did not return a user ID.")
    return {
        "meta_sub": meta_id,
        "email": str(profile.get("email") or "").strip().lower(),
        "name": str(profile.get("name") or "").strip(),
        "avatar_url": str(((profile.get("picture") or {}).get("data") or {}).get("url") or ""),
    }


def complete_meta_login_callback(*, code: str, state: str) -> dict[str, Any]:
    """Validate Meta OAuth state, match/create user per portal policy, and mint single-use handoff."""
    state_key = f"{META_OAUTH_STATE_PREFIX}{state}"
    state_data = cache.get(state_key)
    cache.delete(state_key)
    if not isinstance(state_data, dict):
        raise ValueError("Meta login session expired or invalid. Please try again.")

    portal = str(state_data["portal"])
    tenant_schema = str(state_data["tenant_schema"])
    target_origin = str(state_data["target_origin"]).rstrip("/")
    redirect_uri = str(state_data["redirect_uri"])
    cred_mode = str(state_data["credential_mode"])
    version = str(state_data.get("graph_version") or "v21.0")
    next_path = str(state_data.get("next_path") or "/")

    if cred_mode == "platform":
        creds = resolve_meta_app_credentials(SLUG_META_OAUTH)
        app_id, app_secret = creds["app_id"], creds["app_secret"]
    else:
        with schema_context(tenant_schema):
            from apps.integrations.services.gating import get_tenant_config

            tcfg = get_tenant_config(SLUG_META_OAUTH)
            if tcfg is None:
                raise ValueError("Tenant Meta OAuth configuration missing.")
            app_id = str((tcfg.public_config or {}).get("app_id", "")).strip()
            app_secret = str(tcfg.get_secrets().get("app_secret", "")).strip()

    profile = _exchange_code_for_meta_profile(
        code=code,
        app_id=app_id,
        app_secret=app_secret,
        redirect_uri=redirect_uri,
        version=version,
    )
    meta_sub = profile["meta_sub"]
    email = profile["email"]
    name = profile["name"]

    handoff_payload: dict[str, Any] = {
        "portal": portal,
        "tenant_schema": tenant_schema,
        "next_path": next_path,
    }

    if portal == PORTAL_PLATFORM:
        from apps.tenancy.models import PlatformUserRole, User

        with schema_context(get_public_schema_name()):
            user = User.objects.filter(meta_sub=meta_sub, is_active=True).first()
            if user is None:
                if not email:
                    raise ValueError(
                        "Facebook did not share an email address. Platform Admin login requires a verified email."
                    )
                user = User.objects.filter(email__iexact=email, is_active=True).first()
            if user is None or not PlatformUserRole.objects.filter(user=user).exists():
                raise ValueError(
                    "No active Platform Admin account matches this Facebook account."
                )
            if not user.meta_sub:
                user.meta_sub = meta_sub
                user.save(update_fields=["meta_sub", "updated_at"])
            handoff_payload["user_id"] = str(user.id)

    elif portal == PORTAL_TENANT_STAFF:
        from apps.tenancy.models import User

        with schema_context(tenant_schema):
            user = User.objects.filter(meta_sub=meta_sub, is_active=True).first()
            if user is None:
                if not email:
                    raise ValueError(
                        "Facebook did not share an email address. Staff login requires an account email."
                    )
                user = User.objects.filter(email__iexact=email, is_active=True).first()
            if user is None:
                raise ValueError(
                    "No active workspace staff account matches this Facebook account. Ask your admin to invite you."
                )
            if not user.meta_sub:
                user.meta_sub = meta_sub
                user.save(update_fields=["meta_sub", "updated_at"])
            handoff_payload["user_id"] = str(user.id)

    elif portal == PORTAL_STOREFRONT:
        from apps.ecommerce.models import CustomerAccount
        from apps.inventory.models import Customer

        fallback_email = email or f"fb_{meta_sub}@facebook.local"
        with schema_context(tenant_schema):
            account = CustomerAccount.objects.filter(meta_sub=meta_sub).first()
            if account is None and email:
                account = CustomerAccount.objects.filter(email__iexact=email).first()
            if account is None:
                account = CustomerAccount.objects.filter(
                    email__iexact=fallback_email
                ).first()
            if account is None:
                customer = Customer.objects.filter(email__iexact=fallback_email).first()
                if customer is None:
                    customer = Customer.objects.create(
                        name=name or fallback_email.split("@", 1)[0],
                        email=fallback_email,
                        is_published=True,
                    )
                account = CustomerAccount.objects.create(
                    customer=customer,
                    email=fallback_email,
                    meta_sub=meta_sub,
                    password_hash="!",
                    is_verified=bool(email),
                    is_published=True,
                )
            else:
                if not account.is_active:
                    raise ValueError("This customer account is deactivated.")
                if not account.meta_sub:
                    account.meta_sub = meta_sub
                    account.save(update_fields=["meta_sub", "updated_at"])
            handoff_payload["account_id"] = str(account.id)
    else:
        raise ValueError("Unsupported portal.")

    handoff_code = secrets.token_urlsafe(32)
    cache.set(
        f"{META_OAUTH_HANDOFF_PREFIX}{handoff_code}",
        handoff_payload,
        timeout=META_OAUTH_HANDOFF_TTL,
    )
    qs = urllib.parse.urlencode(
        {
            "source": "meta",
            "portal": portal,
            "code": handoff_code,
            "next": next_path,
        }
    )
    return {
        "handoff_code": handoff_code,
        "redirect_url": f"{target_origin}/auth-handoff?{qs}",
        "portal": portal,
    }


def consume_meta_handoff(code: str) -> dict[str, Any] | None:
    if not code:
        return None
    key = f"{META_OAUTH_HANDOFF_PREFIX}{code}"
    payload = cache.get(key)
    if payload is not None:
        cache.delete(key)
    return payload if isinstance(payload, dict) else None


def _base64url_decode(raw: str) -> bytes:
    padding = "=" * (-len(raw) % 4)
    return base64.urlsafe_b64decode(raw + padding)


def process_meta_data_deletion(signed_request: str) -> dict[str, Any]:
    """Verify Meta's signed_request and unlink `meta_sub` per Meta Data Deletion spec."""
    if not signed_request or "." not in signed_request:
        raise ValueError("Invalid signed_request.")
    encoded_sig, encoded_payload = signed_request.split(".", 1)
    creds = resolve_meta_app_credentials(SLUG_META_OAUTH)
    app_secret = creds["app_secret"]
    if not app_secret:
        raise ValueError("Meta App Secret is not configured.")

    expected_sig = hmac.new(
        app_secret.encode("utf-8"),
        encoded_payload.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    provided_sig = _base64url_decode(encoded_sig)
    if not hmac.compare_digest(expected_sig, provided_sig):
        raise ValueError("Invalid Meta signed_request signature.")

    payload = json.loads(_base64url_decode(encoded_payload).decode("utf-8"))
    meta_user_id = str(payload.get("user_id") or "").strip()
    if meta_user_id:
        from apps.ecommerce.models import CustomerAccount
        from apps.tenancy.models import Tenant, User

        with schema_context(get_public_schema_name()):
            User.objects.filter(meta_sub=meta_user_id).update(meta_sub=None)
            schemas = list(
                Tenant.objects.exclude(schema_name="public").values_list(
                    "schema_name", flat=True
                )
            )
        for schema in schemas:
            try:
                with schema_context(schema):
                    User.objects.filter(meta_sub=meta_user_id).update(meta_sub=None)
                    CustomerAccount.objects.filter(meta_sub=meta_user_id).update(
                        meta_sub=None
                    )
            except Exception:
                continue

    confirmation_code = f"SMDEL-{secrets.token_hex(6).upper()}"
    return {
        "url": f"{get_public_frontend_base()}/privacy?deletion_code={confirmation_code}",
        "confirmation_code": confirmation_code,
    }


def test_meta_oauth_config(
    *, public_config: dict[str, Any], secrets_dict: dict[str, Any], is_platform: bool
) -> dict[str, Any]:
    if is_platform:
        from apps.integrations.services.meta.client import test_meta_app_credentials

        return test_meta_app_credentials(SLUG_META_OAUTH)
    if public_config.get("use_platform_credentials", True):
        creds = resolve_meta_app_credentials(SLUG_META_OAUTH)
        if not creds["is_enabled"] or not creds["app_id"] or not creds["app_secret"]:
            raise ValueError(
                "Platform Meta Business Suite credentials are not active yet. Configure Meta Business Suite or disable Platform-Managed credentials."
            )
        return {
            "ok": True,
            "message": "Using Platform-Managed Meta App credentials — ready for storefront & staff login.",
            "checked_at": timezone.now().isoformat(),
        }
    app_id = str(public_config.get("app_id", "")).strip()
    app_secret = str(secrets_dict.get("app_secret", "")).strip()
    if not app_id or not app_secret:
        raise ValueError("Custom Meta App ID and App Secret are required.")
    data = meta_graph_request(
        "GET",
        "oauth/access_token",
        query={
            "client_id": app_id,
            "client_secret": app_secret,
            "grant_type": "client_credentials",
        },
    )
    if not data.get("access_token"):
        raise ValueError("Meta rejected the custom App ID / App Secret.")
    return {
        "ok": True,
        "message": f"Custom Meta App ({app_id}) verified with Meta Graph API.",
        "checked_at": timezone.now().isoformat(),
    }
