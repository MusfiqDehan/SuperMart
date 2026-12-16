"""Facebook Page Graph API v21.0 service: OAuth, live preview, posts, hybrid scheduling & comments."""

from __future__ import annotations

import secrets
import urllib.parse
from datetime import datetime, timedelta
from typing import Any

from django.core.cache import cache
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, schema_context

from apps.integrations.models import (
    MetaChannelRoute,
    MetaConversationThread,
    MetaSocialPost,
    TenantIntegrationConfig,
)
from apps.integrations.registry import SLUG_FACEBOOK_PAGE, SLUG_INSTAGRAM, SLUG_WHATSAPP
from apps.integrations.services.gating import (
    is_plugin_runtime_ready,
    resolve_meta_app_credentials,
)
from apps.integrations.services.meta.client import (
    META_OAUTH_DIALOG_BASE,
    clear_meta_channel_route,
    exchange_meta_long_lived_token,
    get_meta_callback_url,
    meta_graph_request,
    register_meta_channel_route,
)

META_CONNECT_STATE_PREFIX = "supermart:meta_connect:state:"
META_CONNECT_HANDOFF_PREFIX = "supermart:meta_connect:handoff:"
META_CONNECT_TTL = 600
FB_PREVIEW_CACHE_PREFIX = "supermart:fb_preview:"

FACEBOOK_OAUTH_SCOPES = ",".join(
    [
        "pages_show_list",
        "pages_read_engagement",
        "pages_manage_posts",
        "pages_manage_engagement",
        "pages_manage_metadata",
        "pages_messaging",
        "read_insights",
    ]
)

INSTAGRAM_OAUTH_SCOPES = ",".join(
    [
        "pages_show_list",
        "pages_read_engagement",
        "instagram_basic",
        "instagram_content_publish",
        "instagram_manage_comments",
        "instagram_manage_insights",
        "instagram_manage_messages",
    ]
)

WHATSAPP_OAUTH_SCOPES = ",".join(
    [
        "whatsapp_business_management",
        "whatsapp_business_messaging",
        "business_management",
    ]
)


def _preview_cache_key(schema_name: str) -> str:
    return f"{FB_PREVIEW_CACHE_PREFIX}{schema_name}"


def invalidate_facebook_preview_cache(schema_name: str) -> None:
    cache.delete(_preview_cache_key(schema_name))


def build_meta_channel_oauth_url(*, request, tenant, channel: str) -> str:
    """Start Meta OAuth for Facebook Page, Instagram Business, or WhatsApp Business."""
    if channel not in (SLUG_FACEBOOK_PAGE, SLUG_INSTAGRAM, SLUG_WHATSAPP):
        raise ValueError(f"Unsupported Meta OAuth channel '{channel}'.")
    creds = resolve_meta_app_credentials(channel)
    if not creds["app_id"] or not creds["app_secret"]:
        raise ValueError(
            "Platform Meta App ID and App Secret are not configured yet. Ask Platform Admin to configure Meta Business Suite."
        )
    version = creds["graph_api_version"] or "v21.0"
    redirect_uri = get_meta_callback_url(request, "/api/v1/integrations/meta/callback/")
    state = secrets.token_urlsafe(32)
    scheme = "https" if request.is_secure() else "http"
    target_origin = f"{scheme}://{request.get_host()}"

    cache.set(
        f"{META_CONNECT_STATE_PREFIX}{state}",
        {
            "channel": channel,
            "tenant_id": str(tenant.id),
            "tenant_schema": tenant.schema_name,
            "target_origin": target_origin,
            "redirect_uri": redirect_uri,
            "graph_version": version,
        },
        timeout=META_CONNECT_TTL,
    )

    scope_map = {
        SLUG_FACEBOOK_PAGE: FACEBOOK_OAUTH_SCOPES,
        SLUG_INSTAGRAM: INSTAGRAM_OAUTH_SCOPES,
        SLUG_WHATSAPP: WHATSAPP_OAUTH_SCOPES,
    }
    params: dict[str, str] = {
        "client_id": creds["app_id"],
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": scope_map[channel],
        "state": state,
    }
    if channel == SLUG_WHATSAPP and creds.get("whatsapp_config_id"):
        params["config_id"] = creds["whatsapp_config_id"]

    return f"{META_OAUTH_DIALOG_BASE}/{version}/dialog/oauth?{urllib.parse.urlencode(params)}"


def complete_meta_channel_oauth_callback(*, code: str, state: str) -> dict[str, Any]:
    """Exchange Meta OAuth code, discover selectable Pages / IG / WABA accounts, and mint handoff."""
    state_key = f"{META_CONNECT_STATE_PREFIX}{state}"
    state_data = cache.get(state_key)
    cache.delete(state_key)
    if not isinstance(state_data, dict):
        raise ValueError("Meta connection session expired. Please try again.")

    channel = str(state_data["channel"])
    tenant_schema = str(state_data["tenant_schema"])
    target_origin = str(state_data["target_origin"]).rstrip("/")
    redirect_uri = str(state_data["redirect_uri"])
    version = str(state_data.get("graph_version") or "v21.0")

    creds = resolve_meta_app_credentials(channel)
    token_data = meta_graph_request(
        "GET",
        "oauth/access_token",
        version=version,
        query={
            "client_id": creds["app_id"],
            "client_secret": creds["app_secret"],
            "redirect_uri": redirect_uri,
            "code": code,
        },
    )
    short_token = str(token_data.get("access_token") or "").strip()
    if not short_token:
        raise ValueError("Meta OAuth did not return an access token.")
    long_token = exchange_meta_long_lived_token(
        short_lived_token=short_token,
        app_id=creds["app_id"],
        app_secret=creds["app_secret"],
        version=version,
    )

    accounts: list[dict[str, Any]] = []
    if channel in (SLUG_FACEBOOK_PAGE, SLUG_INSTAGRAM):
        pages_resp = meta_graph_request(
            "GET",
            "me/accounts",
            access_token=long_token,
            version=version,
            query={
                "fields": (
                    "id,name,category,username,access_token,fan_count,followers_count,"
                    "link,picture{url},cover{source},verification_status,"
                    "instagram_business_account{id,username,name,profile_picture_url,followers_count,media_count}"
                ),
                "limit": 50,
            },
        )
        for p in pages_resp.get("data") or []:
            if channel == SLUG_FACEBOOK_PAGE:
                accounts.append(
                    {
                        "id": str(p.get("id") or ""),
                        "name": str(p.get("name") or ""),
                        "username": str(p.get("username") or ""),
                        "category": str(p.get("category") or ""),
                        "followers_count": int(p.get("followers_count") or p.get("fan_count") or 0),
                        "picture_url": str(((p.get("picture") or {}).get("data") or {}).get("url") or ""),
                        "cover_url": str((p.get("cover") or {}).get("source") or ""),
                        "access_token": str(p.get("access_token") or long_token),
                        "has_instagram": bool(p.get("instagram_business_account")),
                    }
                )
            else:
                ig = p.get("instagram_business_account")
                if isinstance(ig, dict) and ig.get("id"):
                    accounts.append(
                        {
                            "id": str(ig.get("id") or ""),
                            "name": str(ig.get("name") or ig.get("username") or p.get("name") or ""),
                            "username": str(ig.get("username") or ""),
                            "linked_page_id": str(p.get("id") or ""),
                            "linked_page_name": str(p.get("name") or ""),
                            "followers_count": int(ig.get("followers_count") or 0),
                            "media_count": int(ig.get("media_count") or 0),
                            "picture_url": str(ig.get("profile_picture_url") or ""),
                            "access_token": str(p.get("access_token") or long_token),
                        }
                    )
    elif channel == SLUG_WHATSAPP:
        biz_resp = meta_graph_request(
            "GET",
            "me/businesses",
            access_token=long_token,
            version=version,
            query={"fields": "id,name,owned_whatsapp_business_accounts{id,name,phone_numbers{id,display_phone_number,verified_name,quality_rating}}"},
        )
        for biz in biz_resp.get("data") or []:
            wabas = (biz.get("owned_whatsapp_business_accounts") or {}).get("data") or []
            for waba in wabas:
                phones = (waba.get("phone_numbers") or {}).get("data") or []
                for ph in phones:
                    accounts.append(
                        {
                            "id": str(ph.get("id") or ""),
                            "waba_id": str(waba.get("id") or ""),
                            "waba_name": str(waba.get("name") or biz.get("name") or ""),
                            "name": str(ph.get("verified_name") or waba.get("name") or ""),
                            "display_phone_number": str(ph.get("display_phone_number") or ""),
                            "quality_rating": str(ph.get("quality_rating") or ""),
                            "access_token": long_token,
                        }
                    )

    handoff = secrets.token_urlsafe(32)
    cache.set(
        f"{META_CONNECT_HANDOFF_PREFIX}{handoff}",
        {
            "channel": channel,
            "tenant_schema": tenant_schema,
            "accounts": accounts,
        },
        timeout=META_CONNECT_TTL,
    )
    sub_route = {
        SLUG_FACEBOOK_PAGE: "facebook",
        SLUG_INSTAGRAM: "instagram",
        SLUG_WHATSAPP: "whatsapp",
    }[channel]
    return {
        "handoff": handoff,
        "redirect_url": f"{target_origin}/dashboard/meta/{sub_route}?meta_handoff={urllib.parse.quote(handoff)}",
    }


def get_meta_oauth_handoff_accounts(*, tenant, channel: str, handoff: str) -> list[dict[str, Any]]:
    """Return non-secret account summaries from a pending Meta OAuth handoff."""
    data = cache.get(f"{META_CONNECT_HANDOFF_PREFIX}{handoff}")
    if (
        not isinstance(data, dict)
        or data.get("channel") != channel
        or data.get("tenant_schema") != tenant.schema_name
    ):
        raise ValueError("Connection picker session expired. Please reconnect.")
    return [
        {k: v for k, v in acct.items() if k != "access_token"}
        for acct in (data.get("accounts") or [])
    ]


def pop_meta_oauth_handoff_account(
    *, tenant, channel: str, handoff: str, account_id: str
) -> dict[str, Any]:
    key = f"{META_CONNECT_HANDOFF_PREFIX}{handoff}"
    data = cache.get(key)
    if (
        not isinstance(data, dict)
        or data.get("channel") != channel
        or data.get("tenant_schema") != tenant.schema_name
    ):
        raise ValueError("Connection picker session expired. Please reconnect.")
    for acct in data.get("accounts") or []:
        if str(acct.get("id")) == str(account_id):
            cache.delete(key)
            return acct
    raise ValueError("Selected account was not found in your Meta authorization session.")


def _fetch_facebook_page_profile(*, page_id: str, access_token: str, version: str = "v21.0") -> dict[str, Any]:
    data = meta_graph_request(
        "GET",
        page_id,
        access_token=access_token,
        version=version,
        query={
            "fields": (
                "id,name,username,category,about,description,website,phone,emails,"
                "fan_count,followers_count,link,verification_status,location,hours,"
                "picture.type(large){url},cover{source}"
            )
        },
    )
    if not data.get("id"):
        raise ValueError("Could not verify Facebook Page with the supplied token.")
    return {
        "id": str(data.get("id") or page_id),
        "name": str(data.get("name") or ""),
        "username": str(data.get("username") or ""),
        "category": str(data.get("category") or ""),
        "about": str(data.get("about") or ""),
        "description": str(data.get("description") or ""),
        "website": str(data.get("website") or ""),
        "phone": str(data.get("phone") or ""),
        "emails": data.get("emails") if isinstance(data.get("emails"), list) else [],
        "fan_count": int(data.get("fan_count") or 0),
        "followers_count": int(data.get("followers_count") or data.get("fan_count") or 0),
        "link": str(data.get("link") or f"https://www.facebook.com/{data.get('id') or page_id}"),
        "verification_status": str(data.get("verification_status") or "not_verified"),
        "location": data.get("location") if isinstance(data.get("location"), dict) else {},
        "hours": data.get("hours") if isinstance(data.get("hours"), dict) else {},
        "picture_url": str(((data.get("picture") or {}).get("data") or {}).get("url") or ""),
        "cover_url": str((data.get("cover") or {}).get("source") or ""),
        "synced_at": timezone.now().isoformat(),
    }


def connect_facebook_page(
    *,
    tenant,
    page_id: str,
    page_access_token: str,
    actor=None,
    connection_mode: str = "oauth",
) -> dict[str, Any]:
    """Validate token, subscribe Page webhooks, register public route, and save encrypted config."""
    creds = resolve_meta_app_credentials(SLUG_FACEBOOK_PAGE)
    version = creds["graph_api_version"] or "v21.0"
    profile = _fetch_facebook_page_profile(
        page_id=page_id.strip(), access_token=page_access_token.strip(), version=version
    )
    resolved_id = profile["id"]

    # Register O(1) webhook route & enforce single-tenant ownership
    register_meta_channel_route(
        tenant=tenant,
        channel=MetaChannelRoute.CHANNEL_FACEBOOK_PAGE,
        external_id=resolved_id,
        display_name=profile["name"],
    )

    # Best-effort subscribe Page to Platform Meta App webhook
    webhook_subscribed = False
    if creds["app_id"] and creds["app_secret"]:
        try:
            meta_graph_request(
                "POST",
                f"{resolved_id}/subscribed_apps",
                access_token=page_access_token.strip(),
                version=version,
                query={"subscribed_fields": "feed,messages,messaging_postbacks"},
            )
            webhook_subscribed = True
        except Exception:
            webhook_subscribed = False

    with schema_context(tenant.schema_name):
        cfg, _ = TenantIntegrationConfig.objects.get_or_create(slug=SLUG_FACEBOOK_PAGE)
        pub = dict(cfg.public_config or {})
        pub.update(
            {
                "page_id": resolved_id,
                "connection_mode": connection_mode,
                "webhook_subscribed": webhook_subscribed,
                "profile_snapshot": profile,
            }
        )
        cfg.is_enabled = True
        cfg.public_config = pub
        sec = cfg.get_secrets()
        sec["page_access_token"] = page_access_token.strip()
        cfg.set_secrets(sec)
        cfg.last_tested_at = timezone.now()
        cfg.last_test_status = cfg.TEST_STATUS_SUCCESS
        cfg.last_test_message = f"Connected to Facebook Page '{profile['name']}'."
        if actor is not None and getattr(actor, "is_authenticated", False):
            cfg.updated_by = actor
        cfg.save()

    invalidate_facebook_preview_cache(tenant.schema_name)
    return profile


def disconnect_facebook_page(*, tenant, actor=None) -> None:
    clear_meta_channel_route(tenant=tenant, channel=MetaChannelRoute.CHANNEL_FACEBOOK_PAGE)
    with schema_context(tenant.schema_name):
        cfg = TenantIntegrationConfig.objects.filter(slug=SLUG_FACEBOOK_PAGE).first()
        if cfg is not None:
            cfg.is_enabled = False
            pub = dict(cfg.public_config or {})
            pub.pop("page_id", None)
            pub.pop("profile_snapshot", None)
            pub["webhook_subscribed"] = False
            cfg.public_config = pub
            cfg.set_secrets({})
            if actor is not None and getattr(actor, "is_authenticated", False):
                cfg.updated_by = actor
            cfg.save()
    invalidate_facebook_preview_cache(tenant.schema_name)


def _require_facebook_page_creds(tenant) -> tuple[str, str, str, TenantIntegrationConfig]:
    ready, cfg = is_plugin_runtime_ready(tenant, SLUG_FACEBOOK_PAGE)
    if not ready or cfg is None:
        raise ValueError("Facebook Page is not connected or enabled for this workspace.")
    pub = cfg.public_config or {}
    sec = cfg.get_secrets()
    page_id = str(pub.get("page_id") or "").strip()
    token = str(sec.get("page_access_token") or "").strip()
    if not page_id or not token:
        raise ValueError("Facebook Page credentials are incomplete.")
    version = resolve_meta_app_credentials(SLUG_FACEBOOK_PAGE)["graph_api_version"] or "v21.0"
    return page_id, token, version, cfg


def get_facebook_live_preview(*, tenant, force_refresh: bool = False) -> dict[str, Any]:
    """Return high-fidelity live Facebook Page profile, feed posts, insights & local stats."""
    ready, cfg = is_plugin_runtime_ready(tenant, SLUG_FACEBOOK_PAGE)
    if not ready or cfg is None:
        creds = resolve_meta_app_credentials(SLUG_FACEBOOK_PAGE)
        return {
            "connected": False,
            "oauth_available": bool(creds["app_id"] and creds["app_secret"]),
            "profile": None,
            "posts": [],
            "insights": {},
            "scheduled_count": 0,
            "unread_messages": 0,
            "storefront_widget": {
                "show_storefront_widget": False,
                "storefront_cta_label": "Message on Messenger",
            },
        }

    cache_key = _preview_cache_key(tenant.schema_name)
    cached_remote = None if force_refresh else cache.get(cache_key)
    page_id, token, version, cfg = _require_facebook_page_creds(tenant)
    pub = cfg.public_config or {}

    if not isinstance(cached_remote, dict):
        profile = _fetch_facebook_page_profile(
            page_id=page_id, access_token=token, version=version
        )
        # Persist latest profile snapshot for storefront dock & Integrations Hub card
        with schema_context(tenant.schema_name):
            pub_copy = dict(cfg.public_config or {})
            pub_copy["profile_snapshot"] = profile
            cfg.public_config = pub_copy
            cfg.save(update_fields=["public_config", "updated_at"])

        posts: list[dict[str, Any]] = []
        try:
            feed_resp = meta_graph_request(
                "GET",
                f"{page_id}/posts",
                access_token=token,
                version=version,
                query={
                    "fields": (
                        "id,message,story,created_time,full_picture,permalink_url,shares,"
                        "reactions.summary(true).limit(0),comments.summary(true).limit(0),"
                        "attachments{media_type,title,url,media{image{src}}}"
                    ),
                    "limit": 12,
                },
            )
            for item in feed_resp.get("data") or []:
                posts.append(
                    {
                        "id": str(item.get("id") or ""),
                        "message": str(item.get("message") or item.get("story") or ""),
                        "created_time": str(item.get("created_time") or ""),
                        "full_picture": str(item.get("full_picture") or ""),
                        "permalink_url": str(item.get("permalink_url") or ""),
                        "shares_count": int((item.get("shares") or {}).get("count") or 0),
                        "reactions_count": int(
                            ((item.get("reactions") or {}).get("summary") or {}).get(
                                "total_count"
                            )
                            or 0
                        ),
                        "comments_count": int(
                            ((item.get("comments") or {}).get("summary") or {}).get(
                                "total_count"
                            )
                            or 0
                        ),
                    }
                )
        except Exception:
            posts = []

        insights = {
            "followers_count": profile["followers_count"],
            "fan_count": profile["fan_count"],
            "reach_28d": 0,
            "engagements_28d": 0,
            "page_views_28d": 0,
        }
        try:
            ins_resp = meta_graph_request(
                "GET",
                f"{page_id}/insights",
                access_token=token,
                version=version,
                query={
                    "metric": "page_impressions_unique,page_post_engagements,page_views_total",
                    "period": "days_28",
                },
            )
            for m in ins_resp.get("data") or []:
                name = m.get("name")
                vals = m.get("values") or []
                latest_val = int(vals[-1].get("value") or 0) if vals and isinstance(vals[-1].get("value"), (int, float)) else 0
                if name == "page_impressions_unique":
                    insights["reach_28d"] = latest_val
                elif name == "page_post_engagements":
                    insights["engagements_28d"] = latest_val
                elif name == "page_views_total":
                    insights["page_views_28d"] = latest_val
        except Exception:
            pass

        cached_remote = {
            "profile": profile,
            "posts": posts,
            "insights": insights,
            "synced_at": timezone.now().isoformat(),
        }
        cache.set(cache_key, cached_remote, timeout=120)

    with schema_context(tenant.schema_name):
        scheduled_count = MetaSocialPost.objects.filter(
            channel=MetaSocialPost.CHANNEL_FACEBOOK_PAGE,
            status__in=[
                MetaSocialPost.STATUS_SCHEDULED_NATIVE,
                MetaSocialPost.STATUS_SCHEDULED_LOCAL,
            ],
        ).count()
        unread_messages = (
            MetaConversationThread.objects.filter(
                channel=MetaConversationThread.CHANNEL_MESSENGER,
                unread_count__gt=0,
            ).count()
        )

    creds = resolve_meta_app_credentials(SLUG_FACEBOOK_PAGE)
    return {
        "connected": True,
        "oauth_available": bool(creds["app_id"] and creds["app_secret"]),
        "connection_mode": str(pub.get("connection_mode") or "manual"),
        "webhook_subscribed": bool(pub.get("webhook_subscribed")),
        **cached_remote,
        "scheduled_count": scheduled_count,
        "unread_messages": unread_messages,
        "storefront_widget": {
            "show_storefront_widget": bool(pub.get("show_storefront_widget", False)),
            "storefront_cta_label": str(
                pub.get("storefront_cta_label") or "Message on Messenger"
            ),
        },
    }


def update_facebook_page_profile(*, tenant, data: dict[str, Any], actor=None) -> dict[str, Any]:
    """Update Facebook Page bio/about/website/phone on Meta & Storefront widget settings locally."""
    page_id, token, version, cfg = _require_facebook_page_creds(tenant)
    graph_updates: dict[str, Any] = {}
    for field in ("about", "description", "website", "phone"):
        if field in data and data[field] is not None:
            graph_updates[field] = str(data[field]).strip()
    if graph_updates:
        meta_graph_request(
            "POST",
            page_id,
            access_token=token,
            version=version,
            form_body=graph_updates,
        )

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

    invalidate_facebook_preview_cache(tenant.schema_name)
    return get_facebook_live_preview(tenant=tenant, force_refresh=True)


def publish_facebook_post(
    *,
    tenant,
    message: str,
    link_url: str = "",
    image_url: str = "",
    product_id=None,
    scheduled_for: datetime | None = None,
    batch_id=None,
    actor=None,
) -> MetaSocialPost:
    """Publish immediately or schedule via Hybrid (Meta Native 10m-30d vs Celery Local)."""
    page_id, token, version, _cfg = _require_facebook_page_creds(tenant)
    clean_msg = (message or "").strip()
    clean_img = (image_url or "").strip()
    clean_link = (link_url or "").strip()
    if not clean_msg and not clean_img and not clean_link:
        raise ValueError("Post message, image URL, or link is required.")

    media_type = (
        MetaSocialPost.MEDIA_IMAGE
        if clean_img
        else MetaSocialPost.MEDIA_LINK
        if clean_link
        else MetaSocialPost.MEDIA_TEXT
    )
    now = timezone.now()

    if scheduled_for is not None:
        if timezone.is_naive(scheduled_for):
            scheduled_for = timezone.make_aware(scheduled_for)
        delta = scheduled_for - now
        # Meta Native scheduling window: 10 minutes to 30 days
        if timedelta(minutes=10) <= delta <= timedelta(days=30):
            ts = int(scheduled_for.timestamp())
            if clean_img:
                resp = meta_graph_request(
                    "POST",
                    f"{page_id}/photos",
                    access_token=token,
                    version=version,
                    form_body={
                        "url": clean_img,
                        "caption": f"{clean_msg}\n{clean_link}".strip() if clean_link else clean_msg,
                        "published": "false",
                        "scheduled_publish_time": str(ts),
                    },
                )
            else:
                payload: dict[str, Any] = {
                    "message": clean_msg,
                    "published": "false",
                    "scheduled_publish_time": str(ts),
                }
                if clean_link:
                    payload["link"] = clean_link
                resp = meta_graph_request(
                    "POST",
                    f"{page_id}/feed",
                    access_token=token,
                    version=version,
                    form_body=payload,
                )
            with schema_context(tenant.schema_name):
                return MetaSocialPost.objects.create(
                    batch_id=batch_id,
                    channel=MetaSocialPost.CHANNEL_FACEBOOK_PAGE,
                    media_type=media_type,
                    status=MetaSocialPost.STATUS_SCHEDULED_NATIVE,
                    message=clean_msg,
                    link_url=clean_link,
                    media_urls=[clean_img] if clean_img else [],
                    product_id=product_id,
                    scheduled_for=scheduled_for,
                    external_post_id=str(resp.get("post_id") or resp.get("id") or ""),
                    created_by=actor if getattr(actor, "is_authenticated", False) else None,
                    is_published=True,
                )

        # Outside Meta's 10m-30d window -> SuperMart Celery Beat Cloud Scheduler
        with schema_context(tenant.schema_name):
            return MetaSocialPost.objects.create(
                batch_id=batch_id,
                channel=MetaSocialPost.CHANNEL_FACEBOOK_PAGE,
                media_type=media_type,
                status=MetaSocialPost.STATUS_SCHEDULED_LOCAL,
                message=clean_msg,
                link_url=clean_link,
                media_urls=[clean_img] if clean_img else [],
                product_id=product_id,
                scheduled_for=scheduled_for,
                created_by=actor if getattr(actor, "is_authenticated", False) else None,
                is_published=True,
            )

    # Publish immediately
    if clean_img:
        resp = meta_graph_request(
            "POST",
            f"{page_id}/photos",
            access_token=token,
            version=version,
            form_body={
                "url": clean_img,
                "caption": f"{clean_msg}\n{clean_link}".strip() if clean_link else clean_msg,
            },
        )
    else:
        payload = {"message": clean_msg}
        if clean_link:
            payload["link"] = clean_link
        resp = meta_graph_request(
            "POST",
            f"{page_id}/feed",
            access_token=token,
            version=version,
            form_body=payload,
        )

    ext_id = str(resp.get("post_id") or resp.get("id") or "")
    invalidate_facebook_preview_cache(tenant.schema_name)
    with schema_context(tenant.schema_name):
        return MetaSocialPost.objects.create(
            batch_id=batch_id,
            channel=MetaSocialPost.CHANNEL_FACEBOOK_PAGE,
            media_type=media_type,
            status=MetaSocialPost.STATUS_PUBLISHED,
            message=clean_msg,
            link_url=clean_link,
            media_urls=[clean_img] if clean_img else [],
            product_id=product_id,
            external_post_id=ext_id,
            permalink_url=f"https://www.facebook.com/{ext_id}" if ext_id else "",
            published_at=now,
            created_by=actor if getattr(actor, "is_authenticated", False) else None,
            is_published=True,
        )


def edit_facebook_post(*, tenant, post_id: str, message: str) -> dict[str, Any]:
    _page_id, token, version, _cfg = _require_facebook_page_creds(tenant)
    resp = meta_graph_request(
        "POST",
        post_id,
        access_token=token,
        version=version,
        form_body={"message": message.strip()},
    )
    invalidate_facebook_preview_cache(tenant.schema_name)
    return resp


def delete_facebook_post(*, tenant, post_id: str) -> dict[str, Any]:
    _page_id, token, version, _cfg = _require_facebook_page_creds(tenant)
    resp = meta_graph_request("DELETE", post_id, access_token=token, version=version)
    invalidate_facebook_preview_cache(tenant.schema_name)
    return resp


def list_facebook_post_comments(*, tenant, post_id: str) -> list[dict[str, Any]]:
    _page_id, token, version, _cfg = _require_facebook_page_creds(tenant)
    resp = meta_graph_request(
        "GET",
        f"{post_id}/comments",
        access_token=token,
        version=version,
        query={
            "fields": (
                "id,from{id,name},message,created_time,like_count,comment_count,is_hidden,"
                "comments{id,from{id,name},message,created_time,like_count}"
            ),
            "order": "reverse_chronological",
            "limit": 50,
        },
    )
    items = []
    for c in resp.get("data") or []:
        replies = [
            {
                "id": str(r.get("id") or ""),
                "author_name": str((r.get("from") or {}).get("name") or "Facebook User"),
                "message": str(r.get("message") or ""),
                "created_time": str(r.get("created_time") or ""),
                "like_count": int(r.get("like_count") or 0),
            }
            for r in ((c.get("comments") or {}).get("data") or [])
        ]
        items.append(
            {
                "id": str(c.get("id") or ""),
                "author_name": str((c.get("from") or {}).get("name") or "Facebook User"),
                "message": str(c.get("message") or ""),
                "created_time": str(c.get("created_time") or ""),
                "like_count": int(c.get("like_count") or 0),
                "is_hidden": bool(c.get("is_hidden", False)),
                "replies": replies,
            }
        )
    return items


def reply_facebook_comment(*, tenant, comment_id: str, message: str) -> dict[str, Any]:
    _page_id, token, version, _cfg = _require_facebook_page_creds(tenant)
    return meta_graph_request(
        "POST",
        f"{comment_id}/comments",
        access_token=token,
        version=version,
        form_body={"message": message.strip()},
    )


def toggle_facebook_comment_hidden(*, tenant, comment_id: str, is_hidden: bool) -> dict[str, Any]:
    _page_id, token, version, _cfg = _require_facebook_page_creds(tenant)
    return meta_graph_request(
        "POST",
        comment_id,
        access_token=token,
        version=version,
        form_body={"is_hidden": "true" if is_hidden else "false"},
    )


def delete_facebook_comment(*, tenant, comment_id: str) -> dict[str, Any]:
    _page_id, token, version, _cfg = _require_facebook_page_creds(tenant)
    return meta_graph_request("DELETE", comment_id, access_token=token, version=version)


def test_facebook_page_config(*, public_config: dict[str, Any], secrets_dict: dict[str, Any]) -> dict[str, Any]:
    page_id = str(public_config.get("page_id") or "").strip()
    token = str(secrets_dict.get("page_access_token") or "").strip()
    if not page_id or not token:
        raise ValueError("Facebook Page ID and Page Access Token are required.")
    version = resolve_meta_app_credentials(SLUG_FACEBOOK_PAGE)["graph_api_version"] or "v21.0"
    profile = _fetch_facebook_page_profile(page_id=page_id, access_token=token, version=version)
    return {
        "ok": True,
        "message": (
            f"Connected to Facebook Page '{profile['name']}' "
            f"({profile['followers_count']} followers)."
        ),
        "profile": profile,
        "checked_at": timezone.now().isoformat(),
    }
