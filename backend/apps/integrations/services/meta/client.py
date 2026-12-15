"""Shared Meta Graph API v21.0, Threads Graph API v1.0, webhook verification & routing helpers."""

from __future__ import annotations

import hashlib
import hmac
import urllib.parse
from typing import Any

from django.conf import settings
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, schema_context

from apps.integrations.models import MetaChannelRoute, TenantIntegrationConfig
from apps.integrations.registry import (
    SLUG_FACEBOOK_PAGE,
    SLUG_INSTAGRAM,
    SLUG_META_SUITE,
    SLUG_THREADS,
    SLUG_WHATSAPP,
)
from apps.integrations.services.gating import (
    is_plugin_runtime_ready,
    resolve_meta_app_credentials,
)
from apps.integrations.services.http_client import http_request_json

META_GRAPH_HOST = "https://graph.facebook.com"
THREADS_GRAPH_HOST = "https://graph.threads.net/v1.0"
META_OAUTH_DIALOG_BASE = "https://www.facebook.com"
THREADS_OAUTH_AUTHORIZE_URL = "https://threads.net/oauth/authorize"
THREADS_OAUTH_TOKEN_URL = "https://graph.threads.net/oauth/access_token"


def get_public_frontend_base(request=None) -> str:
    base = (
        getattr(settings, "PUBLIC_FRONTEND_URL", "").strip()
        or getattr(settings, "FRONTEND_BASE_URL", "").strip()
        or getattr(settings, "BACKEND_BASE_URL", "http://localhost:3002").strip()
    ).rstrip("/")
    if not base and request is not None:
        base = request.build_absolute_uri("/").rstrip("/")
    return base or "http://localhost:3002"


def get_meta_callback_url(request=None, path: str = "/api/v1/integrations/meta/callback/") -> str:
    return f"{get_public_frontend_base(request)}{path}"


def get_meta_webhook_url(request=None) -> str:
    return f"{get_public_frontend_base(request)}/api/v1/integrations/webhooks/meta/"


def meta_graph_url(path: str, version: str = "v21.0") -> str:
    clean_ver = (version or "v21.0").strip().lstrip("/")
    clean_path = path.lstrip("/")
    return f"{META_GRAPH_HOST}/{clean_ver}/{clean_path}"


def threads_graph_url(path: str) -> str:
    clean_path = path.lstrip("/")
    return f"{THREADS_GRAPH_HOST}/{clean_path}"


def meta_graph_request(
    method: str,
    path: str,
    *,
    access_token: str = "",
    version: str = "v21.0",
    query: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    form_body: dict[str, Any] | None = None,
    timeout: int = 25,
) -> dict[str, Any]:
    """Call Meta Graph API v21.0 using Bearer Authorization or query token."""
    headers: dict[str, str] = {}
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"
    _, data = http_request_json(
        method,
        meta_graph_url(path, version=version),
        headers=headers,
        query=query,
        json_body=json_body,
        form_body=form_body,
        timeout=timeout,
    )
    return data


def threads_graph_request(
    method: str,
    path: str,
    *,
    access_token: str = "",
    query: dict[str, Any] | None = None,
    form_body: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    timeout: int = 25,
) -> dict[str, Any]:
    """Call Meta Threads Graph API v1.0."""
    q = dict(query or {})
    if access_token and "access_token" not in q:
        q["access_token"] = access_token
    _, data = http_request_json(
        method,
        threads_graph_url(path),
        query=q or None,
        form_body=form_body,
        json_body=json_body,
        timeout=timeout,
    )
    return data


def exchange_meta_long_lived_token(
    *,
    short_lived_token: str,
    app_id: str,
    app_secret: str,
    version: str = "v21.0",
) -> str:
    """Exchange a short-lived Meta user token for a 60-day long-lived token."""
    try:
        data = meta_graph_request(
            "GET",
            "oauth/access_token",
            version=version,
            query={
                "grant_type": "fb_exchange_token",
                "client_id": app_id,
                "client_secret": app_secret,
                "fb_exchange_token": short_lived_token,
            },
        )
        return str(data.get("access_token") or short_lived_token).strip()
    except Exception:
        return short_lived_token


def verify_meta_webhook_signature(
    *, raw_body: bytes, sig_header: str, app_secret: str
) -> bool:
    """Verify Meta's `X-Hub-Signature-256: sha256=<hex>` header in constant time."""
    if not sig_header or not app_secret:
        return False
    provided = sig_header.strip()
    if provided.startswith("sha256="):
        provided = provided[7:]
    expected = hmac.new(
        app_secret.strip().encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, provided)


def test_meta_app_credentials(channel_slug: str = SLUG_META_SUITE) -> dict[str, Any]:
    """Verify Platform Meta App (or Threads App) credentials live against Meta."""
    creds = resolve_meta_app_credentials(channel_slug)
    if channel_slug == SLUG_THREADS:
        app_id = creds["threads_app_id"]
        app_secret = creds["threads_app_secret"]
        if not app_id or not app_secret:
            raise ValueError("Threads App ID and Threads App Secret are required.")
        return {
            "ok": True,
            "message": f"Threads App ID ({app_id[:6]}…) and App Secret are configured.",
            "checked_at": timezone.now().isoformat(),
        }

    app_id = creds["app_id"]
    app_secret = creds["app_secret"]
    if not app_id or not app_secret:
        raise ValueError("Meta App ID and Meta App Secret are required.")
    data = meta_graph_request(
        "GET",
        "oauth/access_token",
        version=creds["graph_api_version"],
        query={
            "client_id": app_id,
            "client_secret": app_secret,
            "grant_type": "client_credentials",
        },
    )
    if not data.get("access_token"):
        raise ValueError("Meta did not issue an App Access Token. Check App ID and App Secret.")
    return {
        "ok": True,
        "message": (
            f"Meta App ({app_id}) verified via Graph API {creds['graph_api_version']}. "
            f"Shared credentials ready for Facebook, Instagram, WhatsApp & Meta Login."
        ),
        "checked_at": timezone.now().isoformat(),
    }


def register_meta_channel_route(
    *,
    tenant,
    channel: str,
    external_id: str,
    display_name: str = "",
    waba_id: str = "",
) -> MetaChannelRoute:
    """Register (channel, external_id) -> tenant in public schema, blocking cross-tenant hijack."""
    clean_id = str(external_id or "").strip()
    if not clean_id:
        raise ValueError("External Meta account/page ID is required.")
    with schema_context(get_public_schema_name()):
        existing = MetaChannelRoute.objects.filter(
            channel=channel, external_id=clean_id
        ).first()
        if existing is not None and existing.tenant_id != tenant.id:
            raise ValueError(
                f"This {channel.replace('_', ' ')} account ({clean_id}) is already connected to another workspace."
            )
        # Single active connection per channel per tenant: remove older routes for this tenant+channel
        MetaChannelRoute.objects.filter(tenant=tenant, channel=channel).exclude(
            external_id=clean_id
        ).delete()
        route, _ = MetaChannelRoute.objects.update_or_create(
            channel=channel,
            external_id=clean_id,
            defaults={
                "tenant": tenant,
                "display_name": display_name[:255],
                "waba_id": str(waba_id or "").strip()[:128],
            },
        )
        return route


def clear_meta_channel_route(*, tenant, channel: str) -> None:
    with schema_context(get_public_schema_name()):
        MetaChannelRoute.objects.filter(tenant=tenant, channel=channel).delete()


def resolve_tenant_for_meta_route(*, channel: str, external_id: str):
    """Lookup owning Tenant for an incoming Meta webhook entry ID in O(1)."""
    clean_id = str(external_id or "").strip()
    if not clean_id:
        return None
    with schema_context(get_public_schema_name()):
        route = (
            MetaChannelRoute.objects.filter(channel=channel, external_id=clean_id)
            .select_related("tenant")
            .first()
        )
        if route is None and channel == MetaChannelRoute.CHANNEL_WHATSAPP:
            route = (
                MetaChannelRoute.objects.filter(channel=channel, waba_id=clean_id)
                .select_related("tenant")
                .first()
            )
        return route.tenant if route else None


def _digits_only(phone: str) -> str:
    return "".join(ch for ch in str(phone or "") if ch.isdigit())


def get_public_meta_storefront_dock(tenant) -> dict[str, Any]:
    """Return non-sensitive social/chat dock links for enabled & widget-opted-in Meta channels."""
    if tenant is None:
        return {"enabled": False, "items": []}

    items: list[dict[str, Any]] = []
    # 1. WhatsApp
    wa_ready, wa_cfg = is_plugin_runtime_ready(tenant, SLUG_WHATSAPP)
    if wa_ready and wa_cfg is not None:
        pub = wa_cfg.public_config or {}
        if pub.get("show_storefront_widget"):
            profile = pub.get("profile_snapshot") or {}
            phone = _digits_only(
                pub.get("display_phone_number") or profile.get("display_phone_number") or ""
            )
            if phone:
                prefill = str(pub.get("storefront_prefill_message") or "").strip()
                qs = f"?text={urllib.parse.quote(prefill)}" if prefill else ""
                items.append(
                    {
                        "channel": "whatsapp",
                        "label": str(pub.get("storefront_cta_label") or "Chat on WhatsApp"),
                        "url": f"https://wa.me/{phone}{qs}",
                        "handle": pub.get("display_phone_number") or f"+{phone}",
                        "avatar_url": profile.get("profile_picture_url") or "",
                    }
                )

    # 2. Facebook Page & Messenger
    fb_ready, fb_cfg = is_plugin_runtime_ready(tenant, SLUG_FACEBOOK_PAGE)
    if fb_ready and fb_cfg is not None:
        pub = fb_cfg.public_config or {}
        if pub.get("show_storefront_widget"):
            profile = pub.get("profile_snapshot") or {}
            page_id = str(pub.get("page_id") or "").strip()
            username = str(profile.get("username") or "").strip()
            target = username or page_id
            if target:
                items.append(
                    {
                        "channel": "facebook_messenger",
                        "label": str(pub.get("storefront_cta_label") or "Message on Messenger"),
                        "url": f"https://m.me/{target}",
                        "page_url": str(profile.get("link") or f"https://facebook.com/{target}"),
                        "handle": profile.get("name") or target,
                        "avatar_url": profile.get("picture_url") or "",
                    }
                )

    # 3. Instagram
    ig_ready, ig_cfg = is_plugin_runtime_ready(tenant, SLUG_INSTAGRAM)
    if ig_ready and ig_cfg is not None:
        pub = ig_cfg.public_config or {}
        if pub.get("show_storefront_widget"):
            profile = pub.get("profile_snapshot") or {}
            username = str(profile.get("username") or "").strip().lstrip("@")
            if username:
                items.append(
                    {
                        "channel": "instagram",
                        "label": str(pub.get("storefront_cta_label") or "Follow on Instagram"),
                        "url": f"https://instagram.com/{username}",
                        "handle": f"@{username}",
                        "avatar_url": profile.get("profile_picture_url") or "",
                    }
                )

    # 4. Threads
    th_ready, th_cfg = is_plugin_runtime_ready(tenant, SLUG_THREADS)
    if th_ready and th_cfg is not None:
        pub = th_cfg.public_config or {}
        if pub.get("show_storefront_widget"):
            profile = pub.get("profile_snapshot") or {}
            username = str(profile.get("username") or "").strip().lstrip("@")
            if username:
                items.append(
                    {
                        "channel": "threads",
                        "label": str(pub.get("storefront_cta_label") or "Follow on Threads"),
                        "url": f"https://www.threads.net/@{username}",
                        "handle": f"@{username}",
                        "avatar_url": profile.get("threads_profile_picture_url") or "",
                    }
                )

    return {"enabled": len(items) > 0, "items": items}
