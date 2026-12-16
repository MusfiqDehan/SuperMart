"""Unified Meta Webhook Ingestion, Omnichannel Inbox, Auto-Reply Engine & Cross-Post Orchestrator."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Any

from django.db.models import F
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, schema_context

from apps.integrations.models import (
    MetaAutoReplyRule,
    MetaChannelRoute,
    MetaConversationThread,
    MetaMessage,
    MetaSocialPost,
    TenantIntegrationConfig,
)
from apps.integrations.registry import (
    SLUG_FACEBOOK_PAGE,
    SLUG_INSTAGRAM,
    SLUG_THREADS,
    SLUG_WHATSAPP,
)
from apps.integrations.services.gating import resolve_meta_app_credentials
from apps.integrations.services.meta.client import (
    meta_graph_request,
    resolve_tenant_for_meta_route,
)
from apps.integrations.services.meta.facebook import (
    invalidate_facebook_preview_cache,
    publish_facebook_post,
)
from apps.integrations.services.meta.instagram import publish_instagram_post
from apps.integrations.services.meta.threads import publish_threads_post
from apps.integrations.services.meta.whatsapp import (
    normalize_whatsapp_phone,
    send_whatsapp_text_message,
)
from apps.notifications.services import (
    broadcast_ws_event,
    emit_notification,
    tenant_group_name,
)

logger = logging.getLogger(__name__)


def _tenant_storefront_base_url(tenant) -> str:
    from django.conf import settings
    from apps.tenancy.models import Domain

    scheme = getattr(settings, "TENANT_FRONTEND_SCHEME", "http") or "http"
    port = str(getattr(settings, "TENANT_FRONTEND_PORT", "") or "").strip()
    with schema_context(get_public_schema_name()):
        dom = (
            Domain.objects.filter(tenant=tenant)
            .order_by("-is_primary", "id")
            .first()
        )
    if dom:
        host = dom.domain
        if port and port not in ("80", "443") and ":" not in host:
            host = f"{host}:{port}"
        return f"{scheme}://{host}"
    return "http://localhost:3002"


def _render_reply_template(
    *,
    tenant,
    template: str,
    customer_name: str = "",
    linked_product_id=None,
) -> str:
    store_url = _tenant_storefront_base_url(tenant)
    replacements = {
        "{customer_name}": customer_name or "there",
        "{store_name}": getattr(tenant, "name", "") or "our store",
        "{storefront_url}": store_url,
        "{product_name}": "",
        "{product_price}": "",
        "{product_url}": store_url,
    }
    if linked_product_id:
        from apps.inventory.models import POSConfig, Product

        with schema_context(tenant.schema_name):
            prod = Product.objects.filter(pk=linked_product_id).first()
            if prod is not None:
                cfg = POSConfig.objects.first()
                cur = cfg.currency if cfg else "USD"
                replacements["{product_name}"] = prod.name
                replacements["{product_price}"] = f"{cur} {prod.price}"
                replacements["{product_url}"] = f"{store_url}/products/{prod.slug}"

    rendered = template
    for placeholder, val in replacements.items():
        rendered = rendered.replace(placeholder, val)
    return rendered.strip()


def _send_channel_outbound_text(
    *, tenant, channel: str, external_user_id: str, text: str
) -> str:
    """Dispatch an outbound text message on Messenger, IG DM, or WhatsApp; returns external mid."""
    if channel == MetaConversationThread.CHANNEL_WHATSAPP:
        resp = send_whatsapp_text_message(
            tenant=tenant, to_phone=external_user_id, text=text
        )
        msgs = resp.get("messages") or []
        return str((msgs[0] if msgs else {}).get("id") or "")

    slug = (
        SLUG_FACEBOOK_PAGE
        if channel == MetaConversationThread.CHANNEL_MESSENGER
        else SLUG_INSTAGRAM
    )
    version = resolve_meta_app_credentials(slug)["graph_api_version"] or "v21.0"
    with schema_context(tenant.schema_name):
        cfg = TenantIntegrationConfig.objects.filter(slug=slug, is_enabled=True).first()
    if cfg is None:
        raise ValueError(f"Channel '{slug}' is not connected.")
    pub = cfg.public_config or {}
    sec = cfg.get_secrets()
    token = str(
        sec.get("page_access_token") if slug == SLUG_FACEBOOK_PAGE else sec.get("access_token")
    ).strip()
    sender_id = str(
        pub.get("page_id") if slug == SLUG_FACEBOOK_PAGE else pub.get("linked_page_id") or pub.get("ig_account_id")
    ).strip()
    if not token or not sender_id:
        raise ValueError(f"Missing credentials for '{slug}'.")

    resp = meta_graph_request(
        "POST",
        f"{sender_id}/messages",
        access_token=token,
        version=version,
        json_body={
            "recipient": {"id": external_user_id},
            "messaging_type": "RESPONSE",
            "message": {"text": text.strip()[:2000]},
        },
    )
    return str(resp.get("message_id") or "")


def send_inbox_reply(
    *, tenant, thread: MetaConversationThread, text: str, actor=None
) -> MetaMessage:
    """Send a human agent reply in Unified Inbox, save MetaMessage, and broadcast WS event."""
    clean = (text or "").strip()
    if not clean:
        raise ValueError("Reply message cannot be empty.")
    ext_mid = _send_channel_outbound_text(
        tenant=tenant,
        channel=thread.channel,
        external_user_id=thread.external_user_id,
        text=clean,
    )
    now = timezone.now()
    with schema_context(tenant.schema_name):
        msg = MetaMessage.objects.create(
            thread=thread,
            external_mid=ext_mid,
            direction=MetaMessage.DIR_OUTBOUND,
            message_type=MetaMessage.TYPE_TEXT,
            text=clean,
            delivery_status=MetaMessage.DELIVERY_SENT,
            sent_by=actor if getattr(actor, "is_authenticated", False) else None,
            sent_at=now,
            is_published=True,
        )
        thread.last_message_preview = clean[:500]
        thread.last_message_at = now
        thread.unread_count = 0
        thread.save(
            update_fields=[
                "last_message_preview",
                "last_message_at",
                "unread_count",
                "updated_at",
            ]
        )
    broadcast_ws_event(
        tenant_group_name(tenant.schema_name),
        "meta.inbox.message",
        {
            "thread_id": str(thread.id),
            "channel": thread.channel,
            "direction": msg.direction,
            "text": msg.text,
            "sender_name": thread.sender_name or thread.external_user_id,
        },
    )
    return msg


def _rule_applies_to_channel(rule: MetaAutoReplyRule, channel: str) -> bool:
    channels = rule.channels if isinstance(rule.channels, list) else []
    return not channels or channel in channels


def _is_within_away_window(rule: MetaAutoReplyRule, now_time) -> bool:
    start = rule.schedule_start_time
    end = rule.schedule_end_time
    if not start or not end:
        return True
    if start <= end:
        return start <= now_time <= end
    # Overnight window (e.g. 22:00 -> 08:00)
    return now_time >= start or now_time <= end


def evaluate_and_dispatch_auto_reply(
    *, tenant, thread: MetaConversationThread, inbound_text: str
) -> MetaMessage | None:
    """Evaluate Welcome -> Keyword -> Away rules and dispatch the highest-priority match."""
    clean_lower = (inbound_text or "").strip().lower()
    now = timezone.now()
    matched_rule: MetaAutoReplyRule | None = None

    with schema_context(tenant.schema_name):
        rules = list(
            MetaAutoReplyRule.objects.filter(is_active=True).order_by("priority", "created_at")
        )

    # 1. Welcome greeting (first inbound message in thread)
    if thread.welcomed_at is None:
        for rule in rules:
            if rule.rule_type == MetaAutoReplyRule.RULE_WELCOME and _rule_applies_to_channel(
                rule, thread.channel
            ):
                matched_rule = rule
                break

    # 2. Keyword trigger rules
    if matched_rule is None and clean_lower:
        for rule in rules:
            if rule.rule_type != MetaAutoReplyRule.RULE_KEYWORD or not _rule_applies_to_channel(
                rule, thread.channel
            ):
                continue
            kws = [str(k).strip().lower() for k in (rule.keywords or []) if str(k).strip()]
            if not kws:
                continue
            hit = (
                any(clean_lower == kw for kw in kws)
                if rule.match_mode == MetaAutoReplyRule.MATCH_EXACT
                else any(kw in clean_lower for kw in kws)
            )
            if hit:
                matched_rule = rule
                break

    # 3. Away / off-hours rule
    if matched_rule is None:
        now_t = timezone.localtime(now).time()
        for rule in rules:
            if (
                rule.rule_type == MetaAutoReplyRule.RULE_AWAY
                and _rule_applies_to_channel(rule, thread.channel)
                and _is_within_away_window(rule, now_t)
            ):
                matched_rule = rule
                break

    if matched_rule is None:
        return None

    reply_body = _render_reply_template(
        tenant=tenant,
        template=matched_rule.reply_text,
        customer_name=thread.sender_name,
        linked_product_id=matched_rule.linked_product_id,
    )
    if not reply_body:
        return None

    try:
        ext_mid = _send_channel_outbound_text(
            tenant=tenant,
            channel=thread.channel,
            external_user_id=thread.external_user_id,
            text=reply_body,
        )
    except Exception:
        logger.debug("Auto-reply dispatch failed for rule %s", matched_rule.id, exc_info=True)
        return None

    with schema_context(tenant.schema_name):
        msg = MetaMessage.objects.create(
            thread=thread,
            external_mid=ext_mid,
            direction=MetaMessage.DIR_AUTO_REPLY,
            message_type=MetaMessage.TYPE_TEXT,
            text=reply_body,
            delivery_status=MetaMessage.DELIVERY_SENT,
            sent_at=now,
            is_published=True,
        )
        updates = ["last_message_preview", "last_message_at", "updated_at"]
        thread.last_message_preview = reply_body[:500]
        thread.last_message_at = now
        if matched_rule.rule_type == MetaAutoReplyRule.RULE_WELCOME:
            thread.welcomed_at = now
            updates.append("welcomed_at")
        thread.save(update_fields=updates)
        MetaAutoReplyRule.objects.filter(pk=matched_rule.pk).update(
            trigger_count=F("trigger_count") + 1
        )

    broadcast_ws_event(
        tenant_group_name(tenant.schema_name),
        "meta.inbox.message",
        {
            "thread_id": str(thread.id),
            "channel": thread.channel,
            "direction": msg.direction,
            "text": msg.text,
            "sender_name": thread.sender_name or thread.external_user_id,
        },
    )
    return msg


def _record_inbound_message(
    *,
    tenant,
    channel: str,
    external_user_id: str,
    external_mid: str,
    text: str,
    sender_name: str = "",
    sender_handle: str = "",
    attachments: list | None = None,
) -> MetaMessage | None:
    now = timezone.now()
    with schema_context(tenant.schema_name):
        if external_mid and MetaMessage.objects.filter(external_mid=external_mid).exists():
            return None

        customer_id = None
        if channel == MetaConversationThread.CHANNEL_WHATSAPP:
            from apps.inventory.models import Customer

            digits = normalize_whatsapp_phone(external_user_id)
            tail = digits[-10:] if len(digits) >= 10 else digits
            if tail:
                cust = Customer.objects.filter(phone__endswith=tail).first()
                if cust:
                    customer_id = cust.id
                    if not sender_name:
                        sender_name = cust.name

        thread, _ = MetaConversationThread.objects.get_or_create(
            channel=channel,
            external_user_id=external_user_id,
            defaults={
                "sender_name": sender_name[:255],
                "sender_handle": sender_handle[:128],
                "customer_id": customer_id,
                "is_published": True,
            },
        )
        thread_updates = [
            "last_message_preview",
            "last_message_at",
            "unread_count",
            "status",
            "updated_at",
        ]
        if sender_name and not thread.sender_name:
            thread.sender_name = sender_name[:255]
            thread_updates.append("sender_name")
        if sender_handle and not thread.sender_handle:
            thread.sender_handle = sender_handle[:128]
            thread_updates.append("sender_handle")
        if customer_id and not thread.customer_id:
            thread.customer_id = customer_id
            thread_updates.append("customer_id")

        preview = (text or "").strip() or (
            "[Attachment]" if attachments else "[Message]"
        )
        msg = MetaMessage.objects.create(
            thread=thread,
            external_mid=external_mid,
            direction=MetaMessage.DIR_INBOUND,
            message_type=MetaMessage.TYPE_IMAGE if attachments else MetaMessage.TYPE_TEXT,
            text=text or "",
            attachments=attachments or [],
            delivery_status=MetaMessage.DELIVERY_RECEIVED,
            sent_at=now,
            is_published=True,
        )
        thread.last_message_preview = preview[:500]
        thread.last_message_at = now
        thread.unread_count = (thread.unread_count or 0) + 1
        thread.status = MetaConversationThread.STATUS_OPEN
        thread.save(update_fields=thread_updates)

    label_map = {
        MetaConversationThread.CHANNEL_MESSENGER: "Messenger",
        MetaConversationThread.CHANNEL_INSTAGRAM_DM: "Instagram DM",
        MetaConversationThread.CHANNEL_WHATSAPP: "WhatsApp",
    }
    broadcast_ws_event(
        tenant_group_name(tenant.schema_name),
        "meta.inbox.message",
        {
            "thread_id": str(thread.id),
            "channel": channel,
            "direction": msg.direction,
            "title": f"New {label_map.get(channel, 'Meta')} message",
            "body": f"{thread.sender_name or thread.external_user_id}: {preview[:120]}",
            "text": msg.text,
            "sender_name": thread.sender_name or thread.external_user_id,
        },
    )
    evaluate_and_dispatch_auto_reply(tenant=tenant, thread=thread, inbound_text=text or "")
    return msg


def process_meta_webhook_payload(payload: dict[str, Any]) -> dict[str, int]:
    """Process incoming Meta webhooks across Facebook Page, Instagram, and WhatsApp."""
    obj_type = str(payload.get("object") or "").strip().lower()
    entries = payload.get("entry") if isinstance(payload.get("entry"), list) else []
    processed_messages = 0
    processed_comments = 0
    processed_statuses = 0

    for entry in entries:
        if not isinstance(entry, dict):
            continue
        entry_id = str(entry.get("id") or "").strip()

        # 1. Facebook Page (Messenger + Feed Comments)
        if obj_type == "page":
            tenant = resolve_tenant_for_meta_route(
                channel=MetaChannelRoute.CHANNEL_FACEBOOK_PAGE, external_id=entry_id
            )
            if tenant is None:
                continue
            for ev in entry.get("messaging") or []:
                msg_obj = ev.get("message") or {}
                if not isinstance(msg_obj, dict) or msg_obj.get("is_echo"):
                    continue
                sender_id = str((ev.get("sender") or {}).get("id") or "").strip()
                if not sender_id or sender_id == entry_id:
                    continue
                saved = _record_inbound_message(
                    tenant=tenant,
                    channel=MetaConversationThread.CHANNEL_MESSENGER,
                    external_user_id=sender_id,
                    external_mid=str(msg_obj.get("mid") or ""),
                    text=str(msg_obj.get("text") or ""),
                    attachments=msg_obj.get("attachments") or [],
                )
                if saved is not None:
                    processed_messages += 1

            for ch in entry.get("changes") or []:
                val = ch.get("value") or {}
                if ch.get("field") == "feed" and val.get("item") == "comment" and val.get("verb") == "add":
                    invalidate_facebook_preview_cache(tenant.schema_name)
                    with schema_context(tenant.schema_name):
                        emit_notification(
                            event_type="meta.comment.new",
                            title="New Facebook Page comment",
                            body=f"{(val.get('from') or {}).get('name', 'Someone')}: {str(val.get('message') or '')[:140]}",
                            action_url="/dashboard/meta/facebook",
                            payload={
                                "channel": "facebook_page",
                                "post_id": str(val.get("post_id") or ""),
                                "comment_id": str(val.get("comment_id") or ""),
                            },
                            send_push=False,
                        )
                    processed_comments += 1

        # 2. Instagram (IG DMs + IG Comments)
        elif obj_type == "instagram":
            tenant = resolve_tenant_for_meta_route(
                channel=MetaChannelRoute.CHANNEL_INSTAGRAM, external_id=entry_id
            )
            if tenant is None:
                continue
            for ev in entry.get("messaging") or []:
                msg_obj = ev.get("message") or {}
                if not isinstance(msg_obj, dict) or msg_obj.get("is_echo"):
                    continue
                sender_id = str((ev.get("sender") or {}).get("id") or "").strip()
                if not sender_id or sender_id == entry_id:
                    continue
                saved = _record_inbound_message(
                    tenant=tenant,
                    channel=MetaConversationThread.CHANNEL_INSTAGRAM_DM,
                    external_user_id=sender_id,
                    external_mid=str(msg_obj.get("mid") or ""),
                    text=str(msg_obj.get("text") or ""),
                    attachments=msg_obj.get("attachments") or [],
                )
                if saved is not None:
                    processed_messages += 1

            for ch in entry.get("changes") or []:
                val = ch.get("value") or {}
                if ch.get("field") == "comments":
                    with schema_context(tenant.schema_name):
                        emit_notification(
                            event_type="meta.comment.new",
                            title="New Instagram comment",
                            body=f"@{(val.get('from') or {}).get('username', 'user')}: {str(val.get('text') or '')[:140]}",
                            action_url="/dashboard/meta/instagram",
                            payload={"channel": "instagram", "comment_id": str(val.get("id") or "")},
                            send_push=False,
                        )
                    processed_comments += 1

        # 3. WhatsApp Business Cloud API (Inbound messages + delivery status receipts)
        elif obj_type == "whatsapp_business_account":
            for ch in entry.get("changes") or []:
                val = ch.get("value") or {}
                meta = val.get("metadata") or {}
                phone_id = str(meta.get("phone_number_id") or entry_id).strip()
                tenant = resolve_tenant_for_meta_route(
                    channel=MetaChannelRoute.CHANNEL_WHATSAPP, external_id=phone_id
                )
                if tenant is None:
                    continue
                contacts = {
                    str(c.get("wa_id") or ""): str((c.get("profile") or {}).get("name") or "")
                    for c in (val.get("contacts") or [])
                    if isinstance(c, dict)
                }
                for m in val.get("messages") or []:
                    if not isinstance(m, dict):
                        continue
                    wa_from = normalize_whatsapp_phone(str(m.get("from") or ""))
                    if not wa_from:
                        continue
                    mtype = str(m.get("type") or "text")
                    body_text = (
                        str((m.get("text") or {}).get("body") or "")
                        if mtype == "text"
                        else f"[{mtype}]"
                    )
                    saved = _record_inbound_message(
                        tenant=tenant,
                        channel=MetaConversationThread.CHANNEL_WHATSAPP,
                        external_user_id=wa_from,
                        external_mid=str(m.get("id") or ""),
                        text=body_text,
                        sender_name=contacts.get(wa_from, ""),
                        sender_handle=f"+{wa_from}",
                    )
                    if saved is not None:
                        processed_messages += 1

                for st in val.get("statuses") or []:
                    mid = str(st.get("id") or "").strip()
                    st_val = str(st.get("status") or "").strip().lower()
                    if mid and st_val in ("sent", "delivered", "read", "failed"):
                        with schema_context(tenant.schema_name):
                            updated = MetaMessage.objects.filter(external_mid=mid).update(
                                delivery_status=st_val
                            )
                            processed_statuses += updated

    return {
        "messages": processed_messages,
        "comments": processed_comments,
        "statuses": processed_statuses,
    }


def build_product_share_defaults(*, tenant, product_id) -> dict[str, Any]:
    """Build rich caption, storefront URL, and primary image URL from a SuperMart product."""
    from apps.inventory.models import POSConfig, Product

    store_url = _tenant_storefront_base_url(tenant)
    with schema_context(tenant.schema_name):
        prod = Product.objects.filter(pk=product_id).first()
        if prod is None:
            raise ValueError("Selected product was not found.")
        cfg = POSConfig.objects.first()
        cur = cfg.currency if cfg else "USD"
        image_url = ""
        if isinstance(prod.images, list) and prod.images:
            raw_img = str(prod.images[0] or "").strip()
            image_url = raw_img if raw_img.startswith("http") else f"{store_url}{raw_img}"
        product_url = f"{store_url}/products/{prod.slug}"
        desc = (prod.description or "").strip()[:180]
        caption = f"{prod.name} — {cur} {prod.price}\n{desc}\n\nShop now: {product_url}".strip()
        return {
            "product_id": str(prod.id),
            "name": prod.name,
            "price": str(prod.price),
            "currency": cur,
            "caption": caption,
            "link_url": product_url,
            "image_url": image_url,
        }


def create_cross_post(
    *,
    tenant,
    channels: list[str],
    message: str = "",
    link_url: str = "",
    media_urls: list[str] | None = None,
    media_type: str = "image",
    product_id=None,
    scheduled_for: datetime | None = None,
    actor=None,
) -> list[MetaSocialPost]:
    """Publish or schedule a post across one or multiple entitled Meta channels."""
    if not channels:
        raise ValueError("Select at least one target channel.")

    clean_msg = (message or "").strip()
    clean_link = (link_url or "").strip()
    urls = [str(u).strip() for u in (media_urls or []) if str(u).strip()]

    if product_id:
        prod_defaults = build_product_share_defaults(tenant=tenant, product_id=product_id)
        if not clean_msg:
            clean_msg = prod_defaults["caption"]
        if not clean_link:
            clean_link = prod_defaults["link_url"]
        if not urls and prod_defaults["image_url"]:
            urls = [prod_defaults["image_url"]]

    batch_id = uuid.uuid4() if len(channels) > 1 else None
    results: list[MetaSocialPost] = []
    for ch in channels:
        if ch == SLUG_FACEBOOK_PAGE:
            post = publish_facebook_post(
                tenant=tenant,
                message=clean_msg,
                link_url=clean_link,
                image_url=urls[0] if urls else "",
                product_id=product_id,
                scheduled_for=scheduled_for,
                batch_id=batch_id,
                actor=actor,
            )
            results.append(post)
        elif ch == SLUG_INSTAGRAM:
            post = publish_instagram_post(
                tenant=tenant,
                caption=f"{clean_msg}\n{clean_link}".strip()
                if clean_link and clean_link not in clean_msg
                else clean_msg,
                media_urls=urls,
                media_type=media_type,
                product_id=product_id,
                scheduled_for=scheduled_for,
                batch_id=batch_id,
                actor=actor,
            )
            results.append(post)
        elif ch == SLUG_THREADS:
            post = publish_threads_post(
                tenant=tenant,
                text=clean_msg,
                image_url=urls[0] if urls else "",
                link_url=clean_link,
                product_id=product_id,
                scheduled_for=scheduled_for,
                batch_id=batch_id,
                actor=actor,
            )
            results.append(post)
        else:
            raise ValueError(f"Unsupported publishing channel '{ch}'.")
    return results


def publish_scheduled_post_now(*, tenant, post: MetaSocialPost) -> MetaSocialPost:
    """Immediately publish a local scheduled MetaSocialPost draft."""
    if post.status not in (
        MetaSocialPost.STATUS_SCHEDULED_LOCAL,
        MetaSocialPost.STATUS_DRAFT,
        MetaSocialPost.STATUS_FAILED,
    ):
        raise ValueError(f"Post with status '{post.status}' cannot be dispatched now.")

    try:
        if post.channel == MetaSocialPost.CHANNEL_FACEBOOK_PAGE:
            published = publish_facebook_post(
                tenant=tenant,
                message=post.message,
                link_url=post.link_url,
                image_url=post.media_urls[0] if post.media_urls else "",
                product_id=post.product_id,
            )
        elif post.channel == MetaSocialPost.CHANNEL_INSTAGRAM:
            published = publish_instagram_post(
                tenant=tenant,
                caption=post.message,
                media_urls=post.media_urls,
                media_type=post.media_type,
                product_id=post.product_id,
            )
        elif post.channel == MetaSocialPost.CHANNEL_THREADS:
            published = publish_threads_post(
                tenant=tenant,
                text=post.message,
                image_url=post.media_urls[0] if post.media_urls else "",
                link_url=post.link_url,
                product_id=post.product_id,
            )
        else:
            raise ValueError(f"Unknown channel '{post.channel}'.")

        with schema_context(tenant.schema_name):
            post.status = MetaSocialPost.STATUS_PUBLISHED
            post.external_post_id = published.external_post_id
            post.permalink_url = published.permalink_url
            post.published_at = published.published_at
            post.error_message = ""
            post.save(
                update_fields=[
                    "status",
                    "external_post_id",
                    "permalink_url",
                    "published_at",
                    "error_message",
                    "updated_at",
                ]
            )
            # Delete the duplicate row created by publish_* so only original scheduled row remains
            if published.pk != post.pk:
                published.delete()
        return post
    except Exception as exc:
        with schema_context(tenant.schema_name):
            post.status = MetaSocialPost.STATUS_FAILED
            post.error_message = str(exc)[:500]
            post.save(update_fields=["status", "error_message", "updated_at"])
        raise
