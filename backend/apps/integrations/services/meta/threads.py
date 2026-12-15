"""Meta Threads Graph API v1.0 service: OAuth, live profile/feed preview, publishing & replies."""

from __future__ import annotations

import secrets
import urllib.parse
from datetime import datetime
from typing import Any

from django.core.cache import cache
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.integrations.models import (
    MetaChannelRoute,
    MetaSocialPost,
    TenantIntegrationConfig,
)
from apps.integrations.registry import SLUG_THREADS
from apps.integrations.services.gating import (
    is_plugin_runtime_ready,
    resolve_meta_app_credentials,
)
from apps.integrations.services.http_client import http_request_json
from apps.integrations.services.meta.client import (
    THREADS_OAUTH_AUTHORIZE_URL,
    THREADS_OAUTH_TOKEN_URL,
    clear_meta_channel_route,
    get_meta_callback_url,
    register_meta_channel_route,
    threads_graph_request,
)

THREADS_STATE_PREFIX = "supermart:threads_oauth:state:"
THREADS_PREVIEW_CACHE_PREFIX = "supermart:threads_preview:"
THREADS_SCOPES = ",".join(
    [
        "threads_basic",
        "threads_content_publish",
        "threads_manage_replies",
        "threads_read_replies",
        "threads_manage_insights",
    ]
)


def invalidate_threads_preview_cache(schema_name: str) -> None:
    cache.delete(f"{THREADS_PREVIEW_CACHE_PREFIX}{schema_name}")


def build_threads_oauth_url(*, request, tenant) -> str:
    creds = resolve_meta_app_credentials(SLUG_THREADS)
    if not creds["threads_app_id"] or not creds["threads_app_secret"]:
        raise ValueError(
            "Threads App ID and Threads App Secret are not configured yet. Ask Platform Admin to configure Meta Business Suite."
        )
    redirect_uri = get_meta_callback_url(request, "/api/v1/integrations/threads/callback/")
    state = secrets.token_urlsafe(32)
    scheme = "https" if request.is_secure() else "http"
    target_origin = f"{scheme}://{request.get_host()}"
    cache.set(
        f"{THREADS_STATE_PREFIX}{state}",
        {
            "tenant_id": str(tenant.id),
            "tenant_schema": tenant.schema_name,
            "target_origin": target_origin,
            "redirect_uri": redirect_uri,
        },
        timeout=600,
    )
    params = urllib.parse.urlencode(
        {
            "client_id": creds["threads_app_id"],
            "redirect_uri": redirect_uri,
            "scope": THREADS_SCOPES,
            "response_type": "code",
            "state": state,
        }
    )
    return f"{THREADS_OAUTH_AUTHORIZE_URL}?{params}"


def complete_threads_oauth_callback(*, code: str, state: str) -> dict[str, Any]:
    from django_tenants.utils import get_public_schema_name
    from apps.tenancy.models import Tenant

    state_key = f"{THREADS_STATE_PREFIX}{state}"
    state_data = cache.get(state_key)
    cache.delete(state_key)
    if not isinstance(state_data, dict):
        raise ValueError("Threads authorization session expired. Please try again.")

    tenant_id = str(state_data["tenant_id"])
    target_origin = str(state_data["target_origin"]).rstrip("/")
    redirect_uri = str(state_data["redirect_uri"])

    creds = resolve_meta_app_credentials(SLUG_THREADS)
    _, tok = http_request_json(
        "POST",
        THREADS_OAUTH_TOKEN_URL,
        form_body={
            "client_id": creds["threads_app_id"],
            "client_secret": creds["threads_app_secret"],
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
            "code": code,
        },
        timeout=20,
    )
    short_token = str(tok.get("access_token") or "").strip()
    user_id = str(tok.get("user_id") or "").strip()
    if not short_token:
        raise ValueError("Threads OAuth did not return an access token.")

    # Exchange for 60-day long-lived Threads token
    long_token = short_token
    try:
        long_resp = threads_graph_request(
            "GET",
            "access_token",
            query={
                "grant_type": "th_exchange_token",
                "client_secret": creds["threads_app_secret"],
                "access_token": short_token,
            },
        )
        long_token = str(long_resp.get("access_token") or short_token).strip()
    except Exception:
        pass

    with schema_context(get_public_schema_name()):
        tenant = Tenant.objects.filter(id=tenant_id).first()
    if tenant is None:
        raise ValueError("Tenant workspace not found.")

    connect_threads_account(
        tenant=tenant,
        threads_user_id=user_id or "me",
        threads_access_token=long_token,
        connection_mode="oauth",
    )
    return {"redirect_url": f"{target_origin}/dashboard/meta/threads?connected=1"}


def _fetch_threads_profile(*, user_id: str, access_token: str) -> dict[str, Any]:
    target = user_id if user_id and user_id != "me" else "me"
    data = threads_graph_request(
        "GET",
        target,
        access_token=access_token,
        query={
            "fields": "id,username,name,threads_profile_picture_url,threads_biography,is_verified"
        },
    )
    if not data.get("id"):
        raise ValueError("Could not verify Threads profile with the supplied token.")
    username = str(data.get("username") or "").strip().lstrip("@")
    return {
        "id": str(data.get("id") or user_id),
        "username": username,
        "name": str(data.get("name") or username),
        "threads_biography": str(data.get("threads_biography") or ""),
        "threads_profile_picture_url": str(data.get("threads_profile_picture_url") or ""),
        "is_verified": bool(data.get("is_verified", False)),
        "link": f"https://www.threads.net/@{username}" if username else "",
        "synced_at": timezone.now().isoformat(),
    }


def connect_threads_account(
    *,
    tenant,
    threads_user_id: str,
    threads_access_token: str,
    actor=None,
    connection_mode: str = "oauth",
) -> dict[str, Any]:
    profile = _fetch_threads_profile(
        user_id=threads_user_id.strip(), access_token=threads_access_token.strip()
    )
    resolved_id = profile["id"]
    register_meta_channel_route(
        tenant=tenant,
        channel=MetaChannelRoute.CHANNEL_THREADS,
        external_id=resolved_id,
        display_name=profile["username"] or profile["name"],
    )
    with schema_context(tenant.schema_name):
        cfg, _ = TenantIntegrationConfig.objects.get_or_create(slug=SLUG_THREADS)
        pub = dict(cfg.public_config or {})
        pub.update(
            {
                "threads_user_id": resolved_id,
                "connection_mode": connection_mode,
                "profile_snapshot": profile,
            }
        )
        cfg.is_enabled = True
        cfg.public_config = pub
        sec = cfg.get_secrets()
        sec["threads_access_token"] = threads_access_token.strip()
        cfg.set_secrets(sec)
        cfg.last_tested_at = timezone.now()
        cfg.last_test_status = cfg.TEST_STATUS_SUCCESS
        cfg.last_test_message = f"Connected to Threads '@{profile['username']}'."
        if actor is not None and getattr(actor, "is_authenticated", False):
            cfg.updated_by = actor
        cfg.save()

    invalidate_threads_preview_cache(tenant.schema_name)
    return profile


def disconnect_threads_account(*, tenant, actor=None) -> None:
    clear_meta_channel_route(tenant=tenant, channel=MetaChannelRoute.CHANNEL_THREADS)
    with schema_context(tenant.schema_name):
        cfg = TenantIntegrationConfig.objects.filter(slug=SLUG_THREADS).first()
        if cfg is not None:
            cfg.is_enabled = False
            pub = dict(cfg.public_config or {})
            pub.pop("threads_user_id", None)
            pub.pop("profile_snapshot", None)
            cfg.public_config = pub
            cfg.set_secrets({})
            if actor is not None and getattr(actor, "is_authenticated", False):
                cfg.updated_by = actor
            cfg.save()
    invalidate_threads_preview_cache(tenant.schema_name)


def _require_threads_creds(tenant) -> tuple[str, str, TenantIntegrationConfig]:
    ready, cfg = is_plugin_runtime_ready(tenant, SLUG_THREADS)
    if not ready or cfg is None:
        raise ValueError("Threads is not connected or enabled for this workspace.")
    pub = cfg.public_config or {}
    sec = cfg.get_secrets()
    uid = str(pub.get("threads_user_id") or "").strip()
    token = str(sec.get("threads_access_token") or "").strip()
    if not uid or not token:
        raise ValueError("Threads credentials are incomplete.")
    return uid, token, cfg


def get_threads_live_preview(*, tenant, force_refresh: bool = False) -> dict[str, Any]:
    ready, cfg = is_plugin_runtime_ready(tenant, SLUG_THREADS)
    creds = resolve_meta_app_credentials(SLUG_THREADS)
    if not ready or cfg is None:
        return {
            "connected": False,
            "oauth_available": bool(creds["threads_app_id"] and creds["threads_app_secret"]),
            "profile": None,
            "threads": [],
            "insights": {},
            "scheduled_count": 0,
            "storefront_widget": {
                "show_storefront_widget": False,
                "storefront_cta_label": "Follow on Threads",
            },
        }

    cache_key = f"{THREADS_PREVIEW_CACHE_PREFIX}{tenant.schema_name}"
    cached_remote = None if force_refresh else cache.get(cache_key)
    uid, token, cfg = _require_threads_creds(tenant)
    pub = cfg.public_config or {}

    if not isinstance(cached_remote, dict):
        profile = _fetch_threads_profile(user_id=uid, access_token=token)
        with schema_context(tenant.schema_name):
            pub_copy = dict(cfg.public_config or {})
            pub_copy["profile_snapshot"] = profile
            cfg.public_config = pub_copy
            cfg.save(update_fields=["public_config", "updated_at"])

        posts: list[dict[str, Any]] = []
        try:
            resp = threads_graph_request(
                "GET",
                f"{uid}/threads",
                access_token=token,
                query={
                    "fields": "id,media_type,media_url,permalink,text,timestamp,username,thumbnail_url",
                    "limit": 12,
                },
            )
            for item in resp.get("data") or []:
                posts.append(
                    {
                        "id": str(item.get("id") or ""),
                        "text": str(item.get("text") or ""),
                        "media_type": str(item.get("media_type") or "TEXT_POST"),
                        "media_url": str(item.get("media_url") or item.get("thumbnail_url") or ""),
                        "permalink": str(item.get("permalink") or ""),
                        "timestamp": str(item.get("timestamp") or ""),
                        "username": str(item.get("username") or profile["username"]),
                    }
                )
        except Exception:
            posts = []

        insights = {
            "followers_count": 0,
            "views": 0,
            "likes": 0,
            "replies": 0,
            "reposts": 0,
        }
        try:
            ins_resp = threads_graph_request(
                "GET",
                f"{uid}/threads_insights",
                access_token=token,
                query={"metric": "views,likes,replies,reposts,followers_count"},
            )
            for m in ins_resp.get("data") or []:
                name = m.get("name")
                total_val = (m.get("total_value") or {}).get("value")
                if total_val is None:
                    vals = m.get("values") or []
                    total_val = vals[-1].get("value") if vals else 0
                if name in insights:
                    insights[name] = int(total_val or 0)
        except Exception:
            pass

        cached_remote = {
            "profile": profile,
            "threads": posts,
            "insights": insights,
            "synced_at": timezone.now().isoformat(),
        }
        cache.set(cache_key, cached_remote, timeout=120)

    with schema_context(tenant.schema_name):
        scheduled_count = MetaSocialPost.objects.filter(
            channel=MetaSocialPost.CHANNEL_THREADS,
            status=MetaSocialPost.STATUS_SCHEDULED_LOCAL,
        ).count()

    return {
        "connected": True,
        "oauth_available": bool(creds["threads_app_id"] and creds["threads_app_secret"]),
        "connection_mode": str(pub.get("connection_mode") or "manual"),
        **cached_remote,
        "scheduled_count": scheduled_count,
        "storefront_widget": {
            "show_storefront_widget": bool(pub.get("show_storefront_widget", False)),
            "storefront_cta_label": str(
                pub.get("storefront_cta_label") or "Follow on Threads"
            ),
        },
    }


def update_threads_settings(*, tenant, data: dict[str, Any], actor=None) -> dict[str, Any]:
    _uid, _token, cfg = _require_threads_creds(tenant)
    with schema_context(tenant.schema_name):
        pub = dict(cfg.public_config or {})
        if "show_storefront_widget" in data:
            pub["show_storefront_widget"] = bool(data["show_storefront_widget"])
        if "storefront_cta_label" in data:
            pub["storefront_cta_label"] = str(data["storefront_cta_label"] or "").strip()[:80]
        cfg.public_config = pub
        if actor is not None and getattr(actor, "is_authenticated", False):
            cfg.updated_by = actor
        cfg.save(update_fields=["public_config", "updated_by", "updated_at"])
    return get_threads_live_preview(tenant=tenant, force_refresh=False)


def publish_threads_post(
    *,
    tenant,
    text: str,
    image_url: str = "",
    link_url: str = "",
    product_id=None,
    scheduled_for: datetime | None = None,
    batch_id=None,
    actor=None,
) -> MetaSocialPost:
    uid, token, _cfg = _require_threads_creds(tenant)
    clean_text = (text or "").strip()
    clean_img = (image_url or "").strip()
    clean_link = (link_url or "").strip()
    full_text = f"{clean_text}\n{clean_link}".strip() if clean_link and clean_link not in clean_text else clean_text
    if not full_text and not clean_img:
        raise ValueError("Thread text or image URL is required.")

    media_type = MetaSocialPost.MEDIA_IMAGE if clean_img else MetaSocialPost.MEDIA_TEXT

    if scheduled_for is not None:
        if timezone.is_naive(scheduled_for):
            scheduled_for = timezone.make_aware(scheduled_for)
        with schema_context(tenant.schema_name):
            return MetaSocialPost.objects.create(
                batch_id=batch_id,
                channel=MetaSocialPost.CHANNEL_THREADS,
                media_type=media_type,
                status=MetaSocialPost.STATUS_SCHEDULED_LOCAL,
                message=full_text[:500],
                link_url=clean_link,
                media_urls=[clean_img] if clean_img else [],
                product_id=product_id,
                scheduled_for=scheduled_for,
                created_by=actor if getattr(actor, "is_authenticated", False) else None,
                is_published=True,
            )

    form: dict[str, Any] = {
        "media_type": "IMAGE" if clean_img else "TEXT",
        "text": full_text[:500],
    }
    if clean_img:
        form["image_url"] = clean_img
    container = threads_graph_request(
        "POST",
        f"{uid}/threads",
        access_token=token,
        form_body=form,
    )
    creation_id = str(container.get("id") or "").strip()
    if not creation_id:
        raise ValueError("Threads API did not return a creation container ID.")

    published = threads_graph_request(
        "POST",
        f"{uid}/threads_publish",
        access_token=token,
        form_body={"creation_id": creation_id},
    )
    ext_id = str(published.get("id") or creation_id)
    invalidate_threads_preview_cache(tenant.schema_name)
    with schema_context(tenant.schema_name):
        return MetaSocialPost.objects.create(
            batch_id=batch_id,
            channel=MetaSocialPost.CHANNEL_THREADS,
            media_type=media_type,
            status=MetaSocialPost.STATUS_PUBLISHED,
            message=full_text[:500],
            link_url=clean_link,
            media_urls=[clean_img] if clean_img else [],
            product_id=product_id,
            external_post_id=ext_id,
            published_at=timezone.now(),
            created_by=actor if getattr(actor, "is_authenticated", False) else None,
            is_published=True,
        )


def list_threads_replies(*, tenant, thread_id: str) -> list[dict[str, Any]]:
    _uid, token, _cfg = _require_threads_creds(tenant)
    resp = threads_graph_request(
        "GET",
        f"{thread_id}/replies",
        access_token=token,
        query={"fields": "id,text,username,timestamp,hide_status,permalink", "limit": 50},
    )
    return [
        {
            "id": str(r.get("id") or ""),
            "author_name": f"@{r.get('username')}" if r.get("username") else "Threads User",
            "message": str(r.get("text") or ""),
            "created_time": str(r.get("timestamp") or ""),
            "is_hidden": str(r.get("hide_status") or "").upper() == "HIDDEN",
            "replies": [],
        }
        for r in (resp.get("data") or [])
    ]


def reply_to_thread(*, tenant, reply_to_id: str, message: str) -> dict[str, Any]:
    uid, token, _cfg = _require_threads_creds(tenant)
    container = threads_graph_request(
        "POST",
        f"{uid}/threads",
        access_token=token,
        form_body={
            "media_type": "TEXT",
            "text": message.strip()[:500],
            "reply_to_id": reply_to_id,
        },
    )
    creation_id = str(container.get("id") or "").strip()
    if not creation_id:
        raise ValueError("Threads reply creation failed.")
    return threads_graph_request(
        "POST",
        f"{uid}/threads_publish",
        access_token=token,
        form_body={"creation_id": creation_id},
    )


def toggle_threads_reply_hidden(*, tenant, reply_id: str, is_hidden: bool) -> dict[str, Any]:
    _uid, token, _cfg = _require_threads_creds(tenant)
    return threads_graph_request(
        "POST",
        f"{reply_id}/manage_reply",
        access_token=token,
        form_body={"hide": "true" if is_hidden else "false"},
    )


def test_threads_config(*, public_config: dict[str, Any], secrets_dict: dict[str, Any]) -> dict[str, Any]:
    uid = str(public_config.get("threads_user_id") or "").strip()
    token = str(secrets_dict.get("threads_access_token") or "").strip()
    if not uid or not token:
        raise ValueError("Threads User ID and Access Token are required.")
    profile = _fetch_threads_profile(user_id=uid, access_token=token)
    return {
        "ok": True,
        "message": f"Connected to Threads '@{profile['username']}'.",
        "profile": profile,
        "checked_at": timezone.now().isoformat(),
    }
