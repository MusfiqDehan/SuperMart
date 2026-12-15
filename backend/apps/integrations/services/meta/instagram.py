"""Instagram Business Graph API v21.0 service: connect, 3-col grid preview, publish & comments."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from django.core.cache import cache
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.integrations.models import (
    MetaChannelRoute,
    MetaConversationThread,
    MetaSocialPost,
    TenantIntegrationConfig,
)
from apps.integrations.registry import SLUG_INSTAGRAM
from apps.integrations.services.gating import (
    is_plugin_runtime_ready,
    resolve_meta_app_credentials,
)
from apps.integrations.services.meta.client import (
    clear_meta_channel_route,
    meta_graph_request,
    register_meta_channel_route,
)

IG_PREVIEW_CACHE_PREFIX = "supermart:ig_preview:"


def invalidate_instagram_preview_cache(schema_name: str) -> None:
    cache.delete(f"{IG_PREVIEW_CACHE_PREFIX}{schema_name}")


def _fetch_instagram_profile(
    *, ig_account_id: str, access_token: str, version: str = "v21.0"
) -> dict[str, Any]:
    data = meta_graph_request(
        "GET",
        ig_account_id,
        access_token=access_token,
        version=version,
        query={
            "fields": (
                "id,username,name,biography,website,profile_picture_url,"
                "followers_count,follows_count,media_count"
            )
        },
    )
    if not data.get("id"):
        raise ValueError("Could not verify Instagram Business account with the supplied token.")
    username = str(data.get("username") or "").strip().lstrip("@")
    return {
        "id": str(data.get("id") or ig_account_id),
        "username": username,
        "name": str(data.get("name") or username),
        "biography": str(data.get("biography") or ""),
        "website": str(data.get("website") or ""),
        "profile_picture_url": str(data.get("profile_picture_url") or ""),
        "followers_count": int(data.get("followers_count") or 0),
        "follows_count": int(data.get("follows_count") or 0),
        "media_count": int(data.get("media_count") or 0),
        "link": f"https://www.instagram.com/{username}/" if username else "",
        "synced_at": timezone.now().isoformat(),
    }


def connect_instagram_account(
    *,
    tenant,
    ig_account_id: str,
    access_token: str,
    linked_page_id: str = "",
    actor=None,
    connection_mode: str = "oauth",
) -> dict[str, Any]:
    creds = resolve_meta_app_credentials(SLUG_INSTAGRAM)
    version = creds["graph_api_version"] or "v21.0"
    profile = _fetch_instagram_profile(
        ig_account_id=ig_account_id.strip(),
        access_token=access_token.strip(),
        version=version,
    )
    resolved_id = profile["id"]
    register_meta_channel_route(
        tenant=tenant,
        channel=MetaChannelRoute.CHANNEL_INSTAGRAM,
        external_id=resolved_id,
        display_name=profile["username"] or profile["name"],
    )

    with schema_context(tenant.schema_name):
        cfg, _ = TenantIntegrationConfig.objects.get_or_create(slug=SLUG_INSTAGRAM)
        pub = dict(cfg.public_config or {})
        pub.update(
            {
                "ig_account_id": resolved_id,
                "linked_page_id": linked_page_id.strip(),
                "connection_mode": connection_mode,
                "profile_snapshot": profile,
            }
        )
        cfg.is_enabled = True
        cfg.public_config = pub
        sec = cfg.get_secrets()
        sec["access_token"] = access_token.strip()
        cfg.set_secrets(sec)
        cfg.last_tested_at = timezone.now()
        cfg.last_test_status = cfg.TEST_STATUS_SUCCESS
        cfg.last_test_message = f"Connected to Instagram '@{profile['username']}'."
        if actor is not None and getattr(actor, "is_authenticated", False):
            cfg.updated_by = actor
        cfg.save()

    invalidate_instagram_preview_cache(tenant.schema_name)
    return profile


def disconnect_instagram_account(*, tenant, actor=None) -> None:
    clear_meta_channel_route(tenant=tenant, channel=MetaChannelRoute.CHANNEL_INSTAGRAM)
    with schema_context(tenant.schema_name):
        cfg = TenantIntegrationConfig.objects.filter(slug=SLUG_INSTAGRAM).first()
        if cfg is not None:
            cfg.is_enabled = False
            pub = dict(cfg.public_config or {})
            pub.pop("ig_account_id", None)
            pub.pop("profile_snapshot", None)
            cfg.public_config = pub
            cfg.set_secrets({})
            if actor is not None and getattr(actor, "is_authenticated", False):
                cfg.updated_by = actor
            cfg.save()
    invalidate_instagram_preview_cache(tenant.schema_name)


def _require_instagram_creds(tenant) -> tuple[str, str, str, TenantIntegrationConfig]:
    ready, cfg = is_plugin_runtime_ready(tenant, SLUG_INSTAGRAM)
    if not ready or cfg is None:
        raise ValueError("Instagram Business is not connected or enabled for this workspace.")
    pub = cfg.public_config or {}
    sec = cfg.get_secrets()
    ig_id = str(pub.get("ig_account_id") or "").strip()
    token = str(sec.get("access_token") or "").strip()
    if not ig_id or not token:
        raise ValueError("Instagram account credentials are incomplete.")
    version = resolve_meta_app_credentials(SLUG_INSTAGRAM)["graph_api_version"] or "v21.0"
    return ig_id, token, version, cfg


def get_instagram_live_preview(*, tenant, force_refresh: bool = False) -> dict[str, Any]:
    """Return high-fidelity live Instagram profile, 3-column media grid & insights."""
    ready, cfg = is_plugin_runtime_ready(tenant, SLUG_INSTAGRAM)
    creds = resolve_meta_app_credentials(SLUG_INSTAGRAM)
    if not ready or cfg is None:
        return {
            "connected": False,
            "oauth_available": bool(creds["app_id"] and creds["app_secret"]),
            "profile": None,
            "media": [],
            "insights": {},
            "scheduled_count": 0,
            "unread_messages": 0,
            "storefront_widget": {
                "show_storefront_widget": False,
                "storefront_cta_label": "Follow on Instagram",
            },
        }

    cache_key = f"{IG_PREVIEW_CACHE_PREFIX}{tenant.schema_name}"
    cached_remote = None if force_refresh else cache.get(cache_key)
    ig_id, token, version, cfg = _require_instagram_creds(tenant)
    pub = cfg.public_config or {}

    if not isinstance(cached_remote, dict):
        profile = _fetch_instagram_profile(
            ig_account_id=ig_id, access_token=token, version=version
        )
        with schema_context(tenant.schema_name):
            pub_copy = dict(cfg.public_config or {})
            pub_copy["profile_snapshot"] = profile
            cfg.public_config = pub_copy
            cfg.save(update_fields=["public_config", "updated_at"])

        media_items: list[dict[str, Any]] = []
        try:
            m_resp = meta_graph_request(
                "GET",
                f"{ig_id}/media",
                access_token=token,
                version=version,
                query={
                    "fields": (
                        "id,caption,media_type,media_url,thumbnail_url,"
                        "permalink,timestamp,like_count,comments_count"
                    ),
                    "limit": 12,
                },
            )
            for item in m_resp.get("data") or []:
                media_items.append(
                    {
                        "id": str(item.get("id") or ""),
                        "caption": str(item.get("caption") or ""),
                        "media_type": str(item.get("media_type") or "IMAGE"),
                        "media_url": str(item.get("media_url") or ""),
                        "thumbnail_url": str(item.get("thumbnail_url") or item.get("media_url") or ""),
                        "permalink": str(item.get("permalink") or ""),
                        "timestamp": str(item.get("timestamp") or ""),
                        "like_count": int(item.get("like_count") or 0),
                        "comments_count": int(item.get("comments_count") or 0),
                    }
                )
        except Exception:
            media_items = []

        insights = {
            "followers_count": profile["followers_count"],
            "follows_count": profile["follows_count"],
            "media_count": profile["media_count"],
            "reach_28d": 0,
            "impressions_28d": 0,
            "profile_views_28d": 0,
        }
        try:
            ins_resp = meta_graph_request(
                "GET",
                f"{ig_id}/insights",
                access_token=token,
                version=version,
                query={"metric": "reach,impressions,profile_views", "period": "days_28"},
            )
            for m in ins_resp.get("data") or []:
                name = m.get("name")
                vals = m.get("values") or []
                latest = int(vals[-1].get("value") or 0) if vals else 0
                if name == "reach":
                    insights["reach_28d"] = latest
                elif name == "impressions":
                    insights["impressions_28d"] = latest
                elif name == "profile_views":
                    insights["profile_views_28d"] = latest
        except Exception:
            pass

        cached_remote = {
            "profile": profile,
            "media": media_items,
            "insights": insights,
            "synced_at": timezone.now().isoformat(),
        }
        cache.set(cache_key, cached_remote, timeout=120)

    with schema_context(tenant.schema_name):
        scheduled_count = MetaSocialPost.objects.filter(
            channel=MetaSocialPost.CHANNEL_INSTAGRAM,
            status=MetaSocialPost.STATUS_SCHEDULED_LOCAL,
        ).count()
        unread_messages = MetaConversationThread.objects.filter(
            channel=MetaConversationThread.CHANNEL_INSTAGRAM_DM,
            unread_count__gt=0,
        ).count()

    return {
        "connected": True,
        "oauth_available": bool(creds["app_id"] and creds["app_secret"]),
        "connection_mode": str(pub.get("connection_mode") or "manual"),
        **cached_remote,
        "scheduled_count": scheduled_count,
        "unread_messages": unread_messages,
        "storefront_widget": {
            "show_storefront_widget": bool(pub.get("show_storefront_widget", False)),
            "storefront_cta_label": str(
                pub.get("storefront_cta_label") or "Follow on Instagram"
            ),
        },
    }


def update_instagram_settings(*, tenant, data: dict[str, Any], actor=None) -> dict[str, Any]:
    _ig_id, _token, _version, cfg = _require_instagram_creds(tenant)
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
    return get_instagram_live_preview(tenant=tenant, force_refresh=False)


def publish_instagram_post(
    *,
    tenant,
    caption: str,
    media_urls: list[str] | None = None,
    media_type: str = "image",
    product_id=None,
    scheduled_for: datetime | None = None,
    batch_id=None,
    actor=None,
) -> MetaSocialPost:
    """Publish a single photo, carousel, or reel via 2-step Instagram Container API, or schedule locally."""
    ig_id, token, version, _cfg = _require_instagram_creds(tenant)
    urls = [str(u).strip() for u in (media_urls or []) if str(u).strip()]
    clean_caption = (caption or "").strip()
    if not urls:
        raise ValueError("Instagram requires at least one public image or video URL.")

    resolved_type = (
        MetaSocialPost.MEDIA_CAROUSEL
        if len(urls) > 1
        else MetaSocialPost.MEDIA_REEL
        if media_type == "reel"
        else MetaSocialPost.MEDIA_IMAGE
    )

    if scheduled_for is not None:
        if timezone.is_naive(scheduled_for):
            scheduled_for = timezone.make_aware(scheduled_for)
        with schema_context(tenant.schema_name):
            return MetaSocialPost.objects.create(
                batch_id=batch_id,
                channel=MetaSocialPost.CHANNEL_INSTAGRAM,
                media_type=resolved_type,
                status=MetaSocialPost.STATUS_SCHEDULED_LOCAL,
                message=clean_caption,
                media_urls=urls,
                product_id=product_id,
                scheduled_for=scheduled_for,
                created_by=actor if getattr(actor, "is_authenticated", False) else None,
                is_published=True,
            )

    # Step 1: Create Container(s)
    if len(urls) > 1:
        child_ids: list[str] = []
        for u in urls[:10]:
            child = meta_graph_request(
                "POST",
                f"{ig_id}/media",
                access_token=token,
                version=version,
                form_body={"image_url": u, "is_carousel_item": "true"},
            )
            if child.get("id"):
                child_ids.append(str(child["id"]))
        container = meta_graph_request(
            "POST",
            f"{ig_id}/media",
            access_token=token,
            version=version,
            form_body={
                "media_type": "CAROUSEL",
                "children": ",".join(child_ids),
                "caption": clean_caption,
            },
        )
    elif resolved_type == MetaSocialPost.MEDIA_REEL:
        container = meta_graph_request(
            "POST",
            f"{ig_id}/media",
            access_token=token,
            version=version,
            form_body={
                "media_type": "REELS",
                "video_url": urls[0],
                "caption": clean_caption,
            },
        )
    else:
        container = meta_graph_request(
            "POST",
            f"{ig_id}/media",
            access_token=token,
            version=version,
            form_body={"image_url": urls[0], "caption": clean_caption},
        )

    creation_id = str(container.get("id") or "").strip()
    if not creation_id:
        raise ValueError("Instagram did not return a media container ID.")

    # Step 2: Publish Container
    published = meta_graph_request(
        "POST",
        f"{ig_id}/media_publish",
        access_token=token,
        version=version,
        form_body={"creation_id": creation_id},
    )
    ext_id = str(published.get("id") or creation_id)
    invalidate_instagram_preview_cache(tenant.schema_name)
    with schema_context(tenant.schema_name):
        return MetaSocialPost.objects.create(
            batch_id=batch_id,
            channel=MetaSocialPost.CHANNEL_INSTAGRAM,
            media_type=resolved_type,
            status=MetaSocialPost.STATUS_PUBLISHED,
            message=clean_caption,
            media_urls=urls,
            product_id=product_id,
            external_post_id=ext_id,
            published_at=timezone.now(),
            created_by=actor if getattr(actor, "is_authenticated", False) else None,
            is_published=True,
        )


def list_instagram_comments(*, tenant, media_id: str) -> list[dict[str, Any]]:
    _ig_id, token, version, _cfg = _require_instagram_creds(tenant)
    resp = meta_graph_request(
        "GET",
        f"{media_id}/comments",
        access_token=token,
        version=version,
        query={
            "fields": "id,username,text,timestamp,like_count,hidden,replies{id,username,text,timestamp,like_count}",
            "limit": 50,
        },
    )
    items = []
    for c in resp.get("data") or []:
        replies = [
            {
                "id": str(r.get("id") or ""),
                "author_name": f"@{r.get('username')}" if r.get("username") else "Instagram User",
                "message": str(r.get("text") or ""),
                "created_time": str(r.get("timestamp") or ""),
                "like_count": int(r.get("like_count") or 0),
            }
            for r in ((c.get("replies") or {}).get("data") or [])
        ]
        items.append(
            {
                "id": str(c.get("id") or ""),
                "author_name": f"@{c.get('username')}" if c.get("username") else "Instagram User",
                "message": str(c.get("text") or ""),
                "created_time": str(c.get("timestamp") or ""),
                "like_count": int(c.get("like_count") or 0),
                "is_hidden": bool(c.get("hidden", False)),
                "replies": replies,
            }
        )
    return items


def reply_instagram_comment(*, tenant, comment_id: str, message: str) -> dict[str, Any]:
    _ig_id, token, version, _cfg = _require_instagram_creds(tenant)
    return meta_graph_request(
        "POST",
        f"{comment_id}/replies",
        access_token=token,
        version=version,
        form_body={"message": message.strip()},
    )


def toggle_instagram_comment_hidden(*, tenant, comment_id: str, is_hidden: bool) -> dict[str, Any]:
    _ig_id, token, version, _cfg = _require_instagram_creds(tenant)
    return meta_graph_request(
        "POST",
        comment_id,
        access_token=token,
        version=version,
        form_body={"hide": "true" if is_hidden else "false"},
    )


def delete_instagram_comment(*, tenant, comment_id: str) -> dict[str, Any]:
    _ig_id, token, version, _cfg = _require_instagram_creds(tenant)
    return meta_graph_request("DELETE", comment_id, access_token=token, version=version)


def test_instagram_config(*, public_config: dict[str, Any], secrets_dict: dict[str, Any]) -> dict[str, Any]:
    ig_id = str(public_config.get("ig_account_id") or "").strip()
    token = str(secrets_dict.get("access_token") or "").strip()
    if not ig_id or not token:
        raise ValueError("Instagram Business Account ID and Access Token are required.")
    version = resolve_meta_app_credentials(SLUG_INSTAGRAM)["graph_api_version"] or "v21.0"
    profile = _fetch_instagram_profile(ig_account_id=ig_id, access_token=token, version=version)
    return {
        "ok": True,
        "message": f"Connected to Instagram '@{profile['username']}' ({profile['followers_count']} followers).",
        "profile": profile,
        "checked_at": timezone.now().isoformat(),
    }
