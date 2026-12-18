"""Tenant Admin REST API views for the Unified Meta Studio (FB, IG, Threads, WhatsApp)."""

from __future__ import annotations

from datetime import time as dt_time
from typing import Any

from django.utils.dateparse import parse_datetime
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.views import APIView

from apps.access.permissions import HasFeaturePermission
from apps.access.services.permissions import user_can
from apps.integrations.models import (
    MetaAutoReplyRule,
    MetaConversationThread,
    MetaMessage,
    MetaSocialPost,
    WhatsAppBroadcastCampaign,
    WhatsAppTemplate,
)
from apps.integrations.registry import (
    META_CHILD_SLUGS,
    SLUG_FACEBOOK_PAGE,
    SLUG_INSTAGRAM,
    SLUG_THREADS,
    SLUG_WHATSAPP,
    get_plugin_permission_classes,
)
from apps.integrations.services.gating import (
    is_plugin_entitled_for_tenant,
    is_plugin_runtime_ready,
)
from apps.integrations.services.meta.facebook import (
    build_meta_channel_oauth_url,
    connect_facebook_page,
    delete_facebook_comment,
    delete_facebook_post,
    disconnect_facebook_page,
    edit_facebook_post,
    get_facebook_live_preview,
    get_meta_oauth_handoff_accounts,
    list_facebook_post_comments,
    pop_meta_oauth_handoff_account,
    reply_facebook_comment,
    toggle_facebook_comment_hidden,
    update_facebook_page_profile,
)
from apps.integrations.services.meta.inbox_and_webhooks import (
    build_product_share_defaults,
    create_cross_post,
    publish_scheduled_post_now,
    send_inbox_reply,
)
from apps.integrations.services.meta.instagram import (
    connect_instagram_account,
    delete_instagram_comment,
    disconnect_instagram_account,
    get_instagram_live_preview,
    list_instagram_comments,
    reply_instagram_comment,
    toggle_instagram_comment_hidden,
    update_instagram_settings,
)
from apps.integrations.services.meta.threads import (
    build_threads_oauth_url,
    connect_threads_account,
    disconnect_threads_account,
    get_threads_live_preview,
    list_threads_replies,
    reply_to_thread,
    toggle_threads_reply_hidden,
    update_threads_settings,
)
from apps.integrations.services.meta.whatsapp import (
    connect_whatsapp_account,
    create_whatsapp_template,
    disconnect_whatsapp_account,
    get_whatsapp_live_preview,
    sync_whatsapp_templates,
    update_whatsapp_profile,
)
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode


def _serialize_social_post(p: MetaSocialPost) -> dict[str, Any]:
    return {
        "id": str(p.id),
        "batch_id": str(p.batch_id) if p.batch_id else None,
        "channel": p.channel,
        "media_type": p.media_type,
        "status": p.status,
        "message": p.message,
        "link_url": p.link_url,
        "media_urls": p.media_urls or [],
        "product_id": str(p.product_id) if p.product_id else None,
        "scheduled_for": p.scheduled_for.isoformat() if p.scheduled_for else None,
        "external_post_id": p.external_post_id,
        "permalink_url": p.permalink_url,
        "published_at": p.published_at.isoformat() if p.published_at else None,
        "error_message": p.error_message,
        "created_at": p.created_at.isoformat(),
    }


def _serialize_thread(t: MetaConversationThread) -> dict[str, Any]:
    return {
        "id": str(t.id),
        "channel": t.channel,
        "external_user_id": t.external_user_id,
        "sender_name": t.sender_name or t.sender_handle or t.external_user_id,
        "sender_handle": t.sender_handle,
        "sender_avatar": t.sender_avatar,
        "last_message_preview": t.last_message_preview,
        "last_message_at": t.last_message_at.isoformat() if t.last_message_at else None,
        "unread_count": t.unread_count,
        "status": t.status,
        "customer_id": str(t.customer_id) if t.customer_id else None,
        "created_at": t.created_at.isoformat(),
    }


def _serialize_message(m: MetaMessage) -> dict[str, Any]:
    return {
        "id": str(m.id),
        "thread_id": str(m.thread_id),
        "external_mid": m.external_mid,
        "direction": m.direction,
        "message_type": m.message_type,
        "text": m.text,
        "attachments": m.attachments or [],
        "delivery_status": m.delivery_status,
        "sent_at": m.sent_at.isoformat(),
    }


def _serialize_auto_reply(r: MetaAutoReplyRule) -> dict[str, Any]:
    return {
        "id": str(r.id),
        "channels": r.channels or [],
        "rule_type": r.rule_type,
        "name": r.name,
        "is_active": r.is_active,
        "keywords": r.keywords or [],
        "match_mode": r.match_mode,
        "reply_text": r.reply_text,
        "linked_product_id": str(r.linked_product_id) if r.linked_product_id else None,
        "schedule_start_time": r.schedule_start_time.strftime("%H:%M") if r.schedule_start_time else None,
        "schedule_end_time": r.schedule_end_time.strftime("%H:%M") if r.schedule_end_time else None,
        "priority": r.priority,
        "trigger_count": r.trigger_count,
    }


def _serialize_wa_template(t: WhatsAppTemplate) -> dict[str, Any]:
    return {
        "id": str(t.id),
        "external_template_id": t.external_template_id,
        "name": t.name,
        "language": t.language,
        "category": t.category,
        "status": t.status,
        "components": t.components or [],
        "last_synced_at": t.last_synced_at.isoformat() if t.last_synced_at else None,
    }


def _serialize_wa_campaign(c: WhatsAppBroadcastCampaign) -> dict[str, Any]:
    return {
        "id": str(c.id),
        "name": c.name,
        "template_id": str(c.template_id),
        "template_name": c.template.name,
        "status": c.status,
        "target_filter": c.target_filter or {},
        "body_variables": c.body_variables or [],
        "scheduled_for": c.scheduled_for.isoformat() if c.scheduled_for else None,
        "total_recipients": c.total_recipients,
        "sent_count": c.sent_count,
        "failed_count": c.failed_count,
        "completed_at": c.completed_at.isoformat() if c.completed_at else None,
        "created_at": c.created_at.isoformat(),
    }


def _parse_hhmm(raw: str | None) -> dt_time | None:
    if not raw or ":" not in str(raw):
        return None
    parts = str(raw).strip().split(":")
    try:
        return dt_time(int(parts[0]), int(parts[1]))
    except (ValueError, IndexError):
        return None


def _entitled_meta_channels_for_user(tenant, user) -> list[str]:
    out = []
    for slug in META_CHILD_SLUGS:
        feat_key = f"integration_{slug}"
        if is_plugin_entitled_for_tenant(tenant, slug) and user_can(user, feat_key, "view"):
            out.append(slug)
    return out


class MetaStudioOverviewView(APIView):
    """Unified Meta Studio overview: entitled channels, connection cards & live counters."""

    permission_classes = [
        HasFeaturePermission.require("integrations", "view"),
        HasFeaturePermission.require("integration_meta_suite", "view"),
    ]

    @extend_schema(
        tags=["Integrations - Meta Studio"],
        summary="Get Meta Studio overview across all entitled channels",
    )
    def get(self, request):
        tenant = getattr(request, "tenant", None)
        entitled = _entitled_meta_channels_for_user(tenant, request.user)
        is_ro = bool(getattr(tenant, "is_read_only", False))

        channels_info: dict[str, Any] = {}
        for slug in entitled:
            ready, cfg = is_plugin_runtime_ready(tenant, slug)
            pub = (cfg.public_config or {}) if cfg else {}
            channels_info[slug] = {
                "slug": slug,
                "entitled": True,
                "connected": ready,
                "can_edit": user_can(request.user, f"integration_{slug}", "edit") and not is_ro,
                "profile_snapshot": pub.get("profile_snapshot") if ready else None,
                "show_storefront_widget": bool(pub.get("show_storefront_widget", False)) if ready else False,
            }

        unread_inbox = MetaConversationThread.objects.filter(unread_count__gt=0).count()
        scheduled_posts = MetaSocialPost.objects.filter(
            status__in=[
                MetaSocialPost.STATUS_SCHEDULED_LOCAL,
                MetaSocialPost.STATUS_SCHEDULED_NATIVE,
            ]
        ).count()
        active_rules = MetaAutoReplyRule.objects.filter(is_active=True).count()

        return success_response(
            data={
                "entitled_channels": entitled,
                "channels": channels_info,
                "unread_inbox_count": unread_inbox,
                "scheduled_posts_count": scheduled_posts,
                "active_auto_reply_rules": active_rules,
                "is_read_only": is_ro,
            }
        )


class MetaChannelOAuthStartView(APIView):
    def get_permissions(self):
        return get_plugin_permission_classes(self.kwargs.get("channel", ""), "edit")

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Start Meta/Threads OAuth connect")
    def get(self, request, channel: str):
        tenant = getattr(request, "tenant", None)
        try:
            if channel == SLUG_THREADS:
                url = build_threads_oauth_url(request=request, tenant=tenant)
            else:
                url = build_meta_channel_oauth_url(
                    request=request, tenant=tenant, channel=channel
                )
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data={"auth_url": url})


class MetaChannelOAuthAccountsView(APIView):
    def get_permissions(self):
        return get_plugin_permission_classes(self.kwargs.get("channel", ""), "edit")

    @extend_schema(
        tags=["Integrations - Meta Studio"],
        summary="List selectable Pages/Accounts from a pending Meta OAuth handoff",
    )
    def get(self, request, channel: str):
        handoff = (request.query_params.get("handoff") or "").strip()
        try:
            items = get_meta_oauth_handoff_accounts(
                tenant=request.tenant, channel=channel, handoff=handoff
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data={"items": items})


class MetaChannelConnectView(APIView):
    def get_permissions(self):
        return get_plugin_permission_classes(self.kwargs.get("channel", ""), "edit")

    @extend_schema(
        tags=["Integrations - Meta Studio"],
        summary="Connect Facebook Page, Instagram, Threads, or WhatsApp via OAuth picker or manual token",
    )
    def post(self, request, channel: str):
        body = request.data if isinstance(request.data, dict) else {}
        handoff = str(body.get("handoff") or "").strip()
        tenant = request.tenant
        try:
            if channel == SLUG_FACEBOOK_PAGE:
                if handoff:
                    acct = pop_meta_oauth_handoff_account(
                        tenant=tenant,
                        channel=SLUG_FACEBOOK_PAGE,
                        handoff=handoff,
                        account_id=str(body.get("account_id") or body.get("page_id") or ""),
                    )
                    profile = connect_facebook_page(
                        tenant=tenant,
                        page_id=acct["id"],
                        page_access_token=acct["access_token"],
                        actor=request.user,
                        connection_mode="oauth",
                    )
                else:
                    profile = connect_facebook_page(
                        tenant=tenant,
                        page_id=str(body.get("page_id") or ""),
                        page_access_token=str(body.get("page_access_token") or ""),
                        actor=request.user,
                        connection_mode="manual",
                    )
            elif channel == SLUG_INSTAGRAM:
                if handoff:
                    acct = pop_meta_oauth_handoff_account(
                        tenant=tenant,
                        channel=SLUG_INSTAGRAM,
                        handoff=handoff,
                        account_id=str(body.get("account_id") or body.get("ig_account_id") or ""),
                    )
                    profile = connect_instagram_account(
                        tenant=tenant,
                        ig_account_id=acct["id"],
                        access_token=acct["access_token"],
                        linked_page_id=str(acct.get("linked_page_id") or ""),
                        actor=request.user,
                        connection_mode="oauth",
                    )
                else:
                    profile = connect_instagram_account(
                        tenant=tenant,
                        ig_account_id=str(body.get("ig_account_id") or ""),
                        access_token=str(body.get("access_token") or ""),
                        linked_page_id=str(body.get("linked_page_id") or ""),
                        actor=request.user,
                        connection_mode="manual",
                    )
            elif channel == SLUG_THREADS:
                profile = connect_threads_account(
                    tenant=tenant,
                    threads_user_id=str(body.get("threads_user_id") or "me"),
                    threads_access_token=str(body.get("threads_access_token") or ""),
                    actor=request.user,
                    connection_mode="manual",
                )
            elif channel == SLUG_WHATSAPP:
                if handoff:
                    acct = pop_meta_oauth_handoff_account(
                        tenant=tenant,
                        channel=SLUG_WHATSAPP,
                        handoff=handoff,
                        account_id=str(body.get("account_id") or body.get("phone_number_id") or ""),
                    )
                    profile = connect_whatsapp_account(
                        tenant=tenant,
                        waba_id=str(acct.get("waba_id") or ""),
                        phone_number_id=acct["id"],
                        access_token=acct["access_token"],
                        display_phone_number=str(acct.get("display_phone_number") or ""),
                        actor=request.user,
                        connection_mode="oauth",
                    )
                else:
                    profile = connect_whatsapp_account(
                        tenant=tenant,
                        waba_id=str(body.get("waba_id") or ""),
                        phone_number_id=str(body.get("phone_number_id") or ""),
                        access_token=str(body.get("access_token") or ""),
                        display_phone_number=str(body.get("display_phone_number") or ""),
                        actor=request.user,
                        connection_mode="manual",
                    )
            else:
                raise ValueError(f"Unsupported channel '{channel}'.")
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data={"profile": profile},
            message=f"{channel.replace('_', ' ').title()} connected successfully.",
        )


class MetaChannelDisconnectView(APIView):
    def get_permissions(self):
        return get_plugin_permission_classes(self.kwargs.get("channel", ""), "edit")

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Disconnect a Meta channel")
    def post(self, request, channel: str):
        tenant = request.tenant
        if channel == SLUG_FACEBOOK_PAGE:
            disconnect_facebook_page(tenant=tenant, actor=request.user)
        elif channel == SLUG_INSTAGRAM:
            disconnect_instagram_account(tenant=tenant, actor=request.user)
        elif channel == SLUG_THREADS:
            disconnect_threads_account(tenant=tenant, actor=request.user)
        elif channel == SLUG_WHATSAPP:
            disconnect_whatsapp_account(tenant=tenant, actor=request.user)
        else:
            return error_response(
                message=f"Unsupported channel '{channel}'.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data={"disconnected": True}, message="Channel disconnected.")


class MetaChannelPreviewView(APIView):
    def get_permissions(self):
        return get_plugin_permission_classes(self.kwargs.get("channel", ""), "view")

    @extend_schema(
        tags=["Integrations - Meta Studio"],
        summary="Fetch high-fidelity live preview data for a connected Meta channel",
    )
    def get(self, request, channel: str):
        force = (request.query_params.get("refresh") or "").lower() in ("1", "true", "yes")
        tenant = request.tenant
        try:
            if channel == SLUG_FACEBOOK_PAGE:
                data = get_facebook_live_preview(tenant=tenant, force_refresh=force)
            elif channel == SLUG_INSTAGRAM:
                data = get_instagram_live_preview(tenant=tenant, force_refresh=force)
            elif channel == SLUG_THREADS:
                data = get_threads_live_preview(tenant=tenant, force_refresh=force)
            elif channel == SLUG_WHATSAPP:
                data = get_whatsapp_live_preview(tenant=tenant, force_refresh=force)
            else:
                raise ValueError(f"Unsupported channel '{channel}'.")
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data=data)


class MetaChannelProfileView(APIView):
    def get_permissions(self):
        return get_plugin_permission_classes(self.kwargs.get("channel", ""), "edit")

    @extend_schema(
        tags=["Integrations - Meta Studio"],
        summary="Update live channel profile metadata and Storefront Social Dock settings",
    )
    def patch(self, request, channel: str):
        body = request.data if isinstance(request.data, dict) else {}
        tenant = request.tenant
        try:
            if channel == SLUG_FACEBOOK_PAGE:
                data = update_facebook_page_profile(
                    tenant=tenant, data=body, actor=request.user
                )
            elif channel == SLUG_INSTAGRAM:
                data = update_instagram_settings(
                    tenant=tenant, data=body, actor=request.user
                )
            elif channel == SLUG_THREADS:
                data = update_threads_settings(
                    tenant=tenant, data=body, actor=request.user
                )
            elif channel == SLUG_WHATSAPP:
                data = update_whatsapp_profile(
                    tenant=tenant, data=body, actor=request.user
                )
            else:
                raise ValueError(f"Unsupported channel '{channel}'.")
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data=data, message="Channel profile & settings updated.")


class MetaProductSharePreviewView(APIView):
    permission_classes = [
        HasFeaturePermission.require("integrations", "view"),
        HasFeaturePermission.require("integration_meta_suite", "view"),
    ]

    @extend_schema(
        tags=["Integrations - Meta Studio"],
        summary="Build auto-filled social caption, storefront link, and image from a SuperMart product",
    )
    def get(self, request, product_id):
        try:
            data = build_product_share_defaults(
                tenant=request.tenant, product_id=product_id
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        return success_response(data=data)


class MetaPostsView(APIView):
    def get_permissions(self):
        level = "view" if self.request.method in ("GET", "HEAD", "OPTIONS") else "edit"
        return [
            HasFeaturePermission.require("integrations", level)(),
            HasFeaturePermission.require("integration_meta_suite", level)(),
        ]

    @extend_schema(
        tags=["Integrations - Meta Studio"],
        summary="List published and scheduled Meta social posts",
    )
    def get(self, request):
        entitled = set(_entitled_meta_channels_for_user(request.tenant, request.user))
        qs = MetaSocialPost.objects.filter(channel__in=entitled)
        ch = (request.query_params.get("channel") or "").strip()
        if ch:
            qs = qs.filter(channel=ch)
        st = (request.query_params.get("status") or "").strip()
        if st:
            qs = qs.filter(status=st)
        return success_response(
            data={"items": [_serialize_social_post(p) for p in qs[:60]]}
        )

    @extend_schema(
        tags=["Integrations - Meta Studio"],
        summary="Publish immediately or schedule a cross-channel post (FB/IG/Threads)",
    )
    def post(self, request):
        body = request.data if isinstance(request.data, dict) else {}
        channels = body.get("channels")
        if isinstance(channels, str):
            channels = [channels]
        if not isinstance(channels, list) or not channels:
            return error_response(
                message="Select at least one channel to publish to.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        # Enforce per-channel entitlement & edit role permission!
        for ch in channels:
            if not is_plugin_entitled_for_tenant(request.tenant, ch) or not user_can(
                request.user, f"integration_{ch}", "edit"
            ):
                return error_response(
                    message=f"You do not have permission to publish to '{ch}'.",
                    error_code=str(ErrorCode.PERMISSION_DENIED),
                    http_status=status.HTTP_403_FORBIDDEN,
                )

        sched_raw = body.get("scheduled_for")
        scheduled_dt = parse_datetime(str(sched_raw)) if sched_raw else None
        if sched_raw and scheduled_dt is None:
            return error_response(
                message="Invalid scheduled_for ISO datetime.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        media_urls = body.get("media_urls")
        if not media_urls and body.get("image_url"):
            media_urls = [body.get("image_url")]

        try:
            posts = create_cross_post(
                tenant=request.tenant,
                channels=channels,
                message=str(body.get("message") or ""),
                link_url=str(body.get("link_url") or ""),
                media_urls=media_urls if isinstance(media_urls, list) else [],
                media_type=str(body.get("media_type") or "image"),
                product_id=body.get("product_id") or None,
                scheduled_for=scheduled_dt,
                actor=request.user,
            )
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data={"items": [_serialize_social_post(p) for p in posts]},
            message=(
                "Post scheduled successfully."
                if scheduled_dt
                else "Published successfully."
            ),
            http_status=status.HTTP_201_CREATED,
        )


class MetaPostDetailView(APIView):
    def get_permissions(self):
        return [
            HasFeaturePermission.require("integrations", "edit")(),
            HasFeaturePermission.require("integration_meta_suite", "edit")(),
        ]

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Edit a live Facebook post or local scheduled post")
    def patch(self, request, post_id: str):
        body = request.data if isinstance(request.data, dict) else {}
        local = MetaSocialPost.objects.filter(pk=post_id).first() if len(post_id) == 36 else None
        if local is not None:
            if not user_can(request.user, f"integration_{local.channel}", "edit"):
                return error_response(
                    message="Permission denied.",
                    error_code=str(ErrorCode.PERMISSION_DENIED),
                    http_status=status.HTTP_403_FORBIDDEN,
                )
            if "message" in body:
                local.message = str(body["message"] or "")
            if "scheduled_for" in body and body["scheduled_for"]:
                dt = parse_datetime(str(body["scheduled_for"]))
                if dt:
                    local.scheduled_for = dt
            local.save()
            return success_response(data=_serialize_social_post(local), message="Post updated.")

        # Otherwise edit live Facebook post directly
        if not user_can(request.user, "integration_facebook_page", "edit"):
            return error_response(
                message="Permission denied.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        try:
            res = edit_facebook_post(
                tenant=request.tenant, post_id=post_id, message=str(body.get("message") or "")
            )
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data=res, message="Live Facebook post updated.")

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Delete a live Facebook post or cancel a scheduled post")
    def delete(self, request, post_id: str):
        local = MetaSocialPost.objects.filter(pk=post_id).first() if len(post_id) == 36 else None
        if local is not None:
            if not user_can(request.user, f"integration_{local.channel}", "edit"):
                return error_response(
                    message="Permission denied.",
                    error_code=str(ErrorCode.PERMISSION_DENIED),
                    http_status=status.HTTP_403_FORBIDDEN,
                )
            if local.status == MetaSocialPost.STATUS_SCHEDULED_NATIVE and local.external_post_id:
                try:
                    delete_facebook_post(tenant=request.tenant, post_id=local.external_post_id)
                except Exception:
                    pass
            local.status = MetaSocialPost.STATUS_CANCELLED
            local.save(update_fields=["status", "updated_at"])
            return success_response(data={"cancelled": True}, message="Scheduled post cancelled.")

        if not user_can(request.user, "integration_facebook_page", "edit"):
            return error_response(
                message="Permission denied.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        try:
            delete_facebook_post(tenant=request.tenant, post_id=post_id)
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data={"deleted": True}, message="Facebook post deleted.")


class MetaScheduledPublishNowView(APIView):
    permission_classes = [
        HasFeaturePermission.require("integrations", "edit"),
        HasFeaturePermission.require("integration_meta_suite", "edit"),
    ]

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Immediately publish a scheduled post")
    def post(self, request, pk):
        post = MetaSocialPost.objects.filter(pk=pk).first()
        if post is None:
            return error_response(
                message="Scheduled post not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        if not user_can(request.user, f"integration_{post.channel}", "edit"):
            return error_response(
                message="Permission denied.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        try:
            updated = publish_scheduled_post_now(tenant=request.tenant, post=post)
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=_serialize_social_post(updated), message="Post published."
        )


class MetaCommentsView(APIView):
    def get_permissions(self):
        return get_plugin_permission_classes(self.kwargs.get("channel", ""), "view")

    @extend_schema(tags=["Integrations - Meta Studio"], summary="List comments/replies on a FB, IG, or Threads post")
    def get(self, request, channel: str, post_id: str):
        try:
            if channel == SLUG_FACEBOOK_PAGE:
                items = list_facebook_post_comments(tenant=request.tenant, post_id=post_id)
            elif channel == SLUG_INSTAGRAM:
                items = list_instagram_comments(tenant=request.tenant, media_id=post_id)
            elif channel == SLUG_THREADS:
                items = list_threads_replies(tenant=request.tenant, thread_id=post_id)
            else:
                raise ValueError(f"Comments not supported for '{channel}'.")
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data={"items": items})


class MetaCommentReplyView(APIView):
    def get_permissions(self):
        return get_plugin_permission_classes(self.kwargs.get("channel", ""), "edit")

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Reply to a Facebook, Instagram, or Threads comment")
    def post(self, request, channel: str, comment_id: str):
        msg = str((request.data or {}).get("message") or "").strip()
        if not msg:
            return error_response(
                message="Reply message is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            if channel == SLUG_FACEBOOK_PAGE:
                res = reply_facebook_comment(
                    tenant=request.tenant, comment_id=comment_id, message=msg
                )
            elif channel == SLUG_INSTAGRAM:
                res = reply_instagram_comment(
                    tenant=request.tenant, comment_id=comment_id, message=msg
                )
            elif channel == SLUG_THREADS:
                res = reply_to_thread(
                    tenant=request.tenant, reply_to_id=comment_id, message=msg
                )
            else:
                raise ValueError(f"Unsupported channel '{channel}'.")
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data=res, message="Reply sent.")


class MetaCommentModerateView(APIView):
    def get_permissions(self):
        return get_plugin_permission_classes(self.kwargs.get("channel", ""), "edit")

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Hide or unhide a comment/reply")
    def patch(self, request, channel: str, comment_id: str):
        is_hidden = bool((request.data or {}).get("is_hidden", True))
        try:
            if channel == SLUG_FACEBOOK_PAGE:
                res = toggle_facebook_comment_hidden(
                    tenant=request.tenant, comment_id=comment_id, is_hidden=is_hidden
                )
            elif channel == SLUG_INSTAGRAM:
                res = toggle_instagram_comment_hidden(
                    tenant=request.tenant, comment_id=comment_id, is_hidden=is_hidden
                )
            elif channel == SLUG_THREADS:
                res = toggle_threads_reply_hidden(
                    tenant=request.tenant, reply_id=comment_id, is_hidden=is_hidden
                )
            else:
                raise ValueError(f"Unsupported channel '{channel}'.")
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=res, message="Comment hidden." if is_hidden else "Comment unhidden."
        )

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Delete a Facebook or Instagram comment")
    def delete(self, request, channel: str, comment_id: str):
        try:
            if channel == SLUG_FACEBOOK_PAGE:
                delete_facebook_comment(tenant=request.tenant, comment_id=comment_id)
            elif channel == SLUG_INSTAGRAM:
                delete_instagram_comment(tenant=request.tenant, comment_id=comment_id)
            else:
                raise ValueError("Threads replies can only be hidden, not deleted via API.")
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(data={"deleted": True}, message="Comment deleted.")


class MetaInboxThreadsView(APIView):
    permission_classes = [
        HasFeaturePermission.require("integrations", "view"),
        HasFeaturePermission.require("integration_meta_suite", "view"),
    ]

    @extend_schema(tags=["Integrations - Meta Studio"], summary="List Unified Inbox threads (Messenger, IG DM, WhatsApp)")
    def get(self, request):
        entitled = set(_entitled_meta_channels_for_user(request.tenant, request.user))
        allowed_inbox_channels = []
        if SLUG_FACEBOOK_PAGE in entitled:
            allowed_inbox_channels.append(MetaConversationThread.CHANNEL_MESSENGER)
        if SLUG_INSTAGRAM in entitled:
            allowed_inbox_channels.append(MetaConversationThread.CHANNEL_INSTAGRAM_DM)
        if SLUG_WHATSAPP in entitled:
            allowed_inbox_channels.append(MetaConversationThread.CHANNEL_WHATSAPP)

        qs = MetaConversationThread.objects.filter(channel__in=allowed_inbox_channels)
        ch = (request.query_params.get("channel") or "").strip()
        if ch:
            qs = qs.filter(channel=ch)
        st = (request.query_params.get("status") or "").strip()
        if st:
            qs = qs.filter(status=st)
        search = (request.query_params.get("search") or "").strip()
        if search:
            from django.db.models import Q

            qs = qs.filter(
                Q(sender_name__icontains=search)
                | Q(sender_handle__icontains=search)
                | Q(external_user_id__icontains=search)
                | Q(last_message_preview__icontains=search)
            )
        return success_response(data={"items": [_serialize_thread(t) for t in qs[:100]]})


_INBOX_CHANNEL_TO_SLUG = {
    MetaConversationThread.CHANNEL_MESSENGER: SLUG_FACEBOOK_PAGE,
    MetaConversationThread.CHANNEL_INSTAGRAM_DM: SLUG_INSTAGRAM,
    MetaConversationThread.CHANNEL_WHATSAPP: SLUG_WHATSAPP,
}


def _check_thread_channel_permission(request, thread: MetaConversationThread, level: str):
    from apps.access.services.permissions import user_can
    from apps.integrations.services.gating import is_plugin_entitled_for_tenant

    slug = _INBOX_CHANNEL_TO_SLUG.get(thread.channel)
    if not slug:
        return None
    if not is_plugin_entitled_for_tenant(request.tenant, slug) or not user_can(
        request.user, f"integration_{slug}", level
    ):
        return error_response(
            message="You do not have permission for this messaging channel.",
            error_code=str(ErrorCode.PERMISSION_DENIED),
            http_status=status.HTTP_403_FORBIDDEN,
        )
    return None


class MetaInboxThreadDetailView(APIView):
    permission_classes = [
        HasFeaturePermission.require("integrations", "edit"),
        HasFeaturePermission.require("integration_meta_suite", "edit"),
    ]

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Update thread status (open/resolved)")
    def patch(self, request, pk):
        thread = MetaConversationThread.objects.filter(pk=pk).first()
        if thread is None:
            return error_response(
                message="Conversation thread not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        denied = _check_thread_channel_permission(request, thread, "edit")
        if denied is not None:
            return denied
        new_status = str((request.data or {}).get("status") or "").strip()
        if new_status in (
            MetaConversationThread.STATUS_OPEN,
            MetaConversationThread.STATUS_RESOLVED,
        ):
            thread.status = new_status
            thread.save(update_fields=["status", "updated_at"])
        return success_response(data=_serialize_thread(thread), message="Thread updated.")


class MetaInboxMessagesView(APIView):
    def get_permissions(self):
        level = "view" if self.request.method in ("GET", "HEAD", "OPTIONS") else "edit"
        return [
            HasFeaturePermission.require("integrations", level)(),
            HasFeaturePermission.require("integration_meta_suite", level)(),
        ]

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Fetch thread messages (marks thread read)")
    def get(self, request, pk):
        thread = MetaConversationThread.objects.filter(pk=pk).first()
        if thread is None:
            return error_response(
                message="Conversation thread not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        denied = _check_thread_channel_permission(request, thread, "view")
        if denied is not None:
            return denied
        if thread.unread_count > 0 and not getattr(
            getattr(request, "tenant", None), "is_read_only", False
        ):
            thread.unread_count = 0
            thread.save(update_fields=["unread_count", "updated_at"])
        msgs = list(thread.messages.order_by("sent_at")[:200])
        return success_response(
            data={
                "thread": _serialize_thread(thread),
                "items": [_serialize_message(m) for m in msgs],
            }
        )

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Send a reply in a Unified Inbox conversation")
    def post(self, request, pk):
        thread = MetaConversationThread.objects.filter(pk=pk).first()
        if thread is None:
            return error_response(
                message="Conversation thread not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        denied = _check_thread_channel_permission(request, thread, "edit")
        if denied is not None:
            return denied
        text = str((request.data or {}).get("text") or "").strip()
        try:
            msg = send_inbox_reply(
                tenant=request.tenant, thread=thread, text=text, actor=request.user
            )
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=_serialize_message(msg),
            message="Reply sent.",
            http_status=status.HTTP_201_CREATED,
        )


class MetaAutoRepliesView(APIView):
    def get_permissions(self):
        level = "view" if self.request.method in ("GET", "HEAD", "OPTIONS") else "edit"
        return [
            HasFeaturePermission.require("integrations", level)(),
            HasFeaturePermission.require("integration_meta_suite", level)(),
        ]

    @extend_schema(tags=["Integrations - Meta Studio"], summary="List omnichannel auto-reply rules")
    def get(self, request):
        rules = MetaAutoReplyRule.objects.all().order_by("priority", "-created_at")
        return success_response(data={"items": [_serialize_auto_reply(r) for r in rules]})

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Create an omnichannel auto-reply rule")
    def post(self, request):
        body = request.data if isinstance(request.data, dict) else {}
        name = str(body.get("name") or "").strip()
        rule_type = str(body.get("rule_type") or "keyword").strip()
        reply_text = str(body.get("reply_text") or "").strip()
        if not name or not reply_text:
            return error_response(
                message="Rule name and reply_text are required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        keywords = body.get("keywords") or []
        if isinstance(keywords, str):
            keywords = [k.strip() for k in keywords.split(",") if k.strip()]
        rule = MetaAutoReplyRule.objects.create(
            name=name[:120],
            rule_type=rule_type,
            channels=body.get("channels") if isinstance(body.get("channels"), list) else [],
            is_active=bool(body.get("is_active", True)),
            keywords=keywords,
            match_mode=str(body.get("match_mode") or "contains"),
            reply_text=reply_text,
            linked_product_id=body.get("linked_product_id") or None,
            schedule_start_time=_parse_hhmm(body.get("schedule_start_time")),
            schedule_end_time=_parse_hhmm(body.get("schedule_end_time")),
            priority=int(body.get("priority") or 10),
            is_published=True,
        )
        return success_response(
            data=_serialize_auto_reply(rule),
            message="Auto-reply rule created.",
            http_status=status.HTTP_201_CREATED,
        )


class MetaAutoReplyDetailView(APIView):
    permission_classes = [
        HasFeaturePermission.require("integrations", "edit"),
        HasFeaturePermission.require("integration_meta_suite", "edit"),
    ]

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Update an auto-reply rule")
    def patch(self, request, pk):
        rule = MetaAutoReplyRule.objects.filter(pk=pk).first()
        if rule is None:
            return error_response(
                message="Auto-reply rule not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        body = request.data if isinstance(request.data, dict) else {}
        for field in ("name", "rule_type", "match_mode", "reply_text"):
            if field in body and body[field] is not None:
                setattr(rule, field, str(body[field]).strip())
        if "is_active" in body:
            rule.is_active = bool(body["is_active"])
        if "channels" in body and isinstance(body["channels"], list):
            rule.channels = body["channels"]
        if "keywords" in body:
            kws = body["keywords"]
            rule.keywords = (
                [k.strip() for k in kws.split(",") if k.strip()]
                if isinstance(kws, str)
                else (kws if isinstance(kws, list) else [])
            )
        if "linked_product_id" in body:
            rule.linked_product_id = body["linked_product_id"] or None
        if "schedule_start_time" in body:
            rule.schedule_start_time = _parse_hhmm(body["schedule_start_time"])
        if "schedule_end_time" in body:
            rule.schedule_end_time = _parse_hhmm(body["schedule_end_time"])
        if "priority" in body:
            rule.priority = int(body["priority"] or 10)
        rule.save()
        return success_response(data=_serialize_auto_reply(rule), message="Auto-reply rule updated.")

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Delete an auto-reply rule")
    def delete(self, request, pk):
        rule = MetaAutoReplyRule.objects.filter(pk=pk).first()
        if rule is not None:
            rule.delete()
        return success_response(data={"deleted": True}, message="Auto-reply rule deleted.")


class WhatsAppTemplatesView(APIView):
    def get_permissions(self):
        level = "view" if self.request.method in ("GET", "HEAD", "OPTIONS") else "edit"
        return get_plugin_permission_classes(SLUG_WHATSAPP, level)

    @extend_schema(tags=["Integrations - Meta Studio"], summary="List synced WhatsApp Message Templates")
    def get(self, request):
        items = WhatsAppTemplate.objects.all()
        return success_response(data={"items": [_serialize_wa_template(t) for t in items]})

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Create and submit a new WhatsApp Message Template")
    def post(self, request):
        body = request.data if isinstance(request.data, dict) else {}
        try:
            tpl = create_whatsapp_template(
                tenant=request.tenant,
                name=str(body.get("name") or ""),
                category=str(body.get("category") or "UTILITY"),
                language=str(body.get("language") or "en_US"),
                body_text=str(body.get("body_text") or ""),
                header_text=str(body.get("header_text") or ""),
                footer_text=str(body.get("footer_text") or ""),
            )
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=_serialize_wa_template(tpl),
            message="WhatsApp template submitted to Meta for approval.",
            http_status=status.HTTP_201_CREATED,
        )


class WhatsAppTemplatesSyncView(APIView):
    def get_permissions(self):
        return get_plugin_permission_classes(SLUG_WHATSAPP, "edit")

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Sync WhatsApp templates from Meta WABA")
    def post(self, request):
        try:
            synced = sync_whatsapp_templates(tenant=request.tenant)
        except Exception as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data={"items": [_serialize_wa_template(t) for t in synced]},
            message=f"Synced {len(synced)} WhatsApp template(s).",
        )


class WhatsAppCampaignsView(APIView):
    def get_permissions(self):
        level = "view" if self.request.method in ("GET", "HEAD", "OPTIONS") else "edit"
        return get_plugin_permission_classes(SLUG_WHATSAPP, level)

    @extend_schema(tags=["Integrations - Meta Studio"], summary="List WhatsApp broadcast campaigns")
    def get(self, request):
        campaigns = WhatsAppBroadcastCampaign.objects.select_related("template").all()[:50]
        return success_response(
            data={"items": [_serialize_wa_campaign(c) for c in campaigns]}
        )

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Create a WhatsApp broadcast campaign")
    def post(self, request):
        body = request.data if isinstance(request.data, dict) else {}
        tpl = WhatsAppTemplate.objects.filter(pk=body.get("template_id")).first()
        if tpl is None:
            return error_response(
                message="Selected WhatsApp template not found.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        name = str(body.get("name") or "").strip() or f"Broadcast {tpl.name}"
        phones_raw = body.get("phones")
        if isinstance(phones_raw, str):
            phones = [p.strip() for p in phones_raw.replace("\n", ",").split(",") if p.strip()]
        elif isinstance(phones_raw, list):
            phones = [str(p).strip() for p in phones_raw if str(p).strip()]
        else:
            phones = []
        campaign = WhatsAppBroadcastCampaign.objects.create(
            name=name[:160],
            template=tpl,
            status=WhatsAppBroadcastCampaign.STATUS_DRAFT,
            target_filter={"phones": phones} if phones else {"audience": "all_customers"},
            body_variables=body.get("body_variables")
            if isinstance(body.get("body_variables"), list)
            else [],
            created_by=request.user if request.user.is_authenticated else None,
            is_published=True,
        )
        return success_response(
            data=_serialize_wa_campaign(campaign),
            message="Broadcast campaign created.",
            http_status=status.HTTP_201_CREATED,
        )


class WhatsAppCampaignSendView(APIView):
    def get_permissions(self):
        return get_plugin_permission_classes(SLUG_WHATSAPP, "edit")

    @extend_schema(tags=["Integrations - Meta Studio"], summary="Queue a WhatsApp broadcast campaign for asynchronous dispatch")
    def post(self, request, pk):
        from django.db import transaction
        from apps.integrations.tasks import dispatch_whatsapp_broadcast_campaign

        with transaction.atomic():
            campaign = (
                WhatsAppBroadcastCampaign.objects.select_for_update()
                .filter(pk=pk)
                .first()
            )
            if campaign is None:
                return error_response(
                    message="Broadcast campaign not found.",
                    error_code=str(ErrorCode.NOT_FOUND),
                    http_status=status.HTTP_404_NOT_FOUND,
                )
            if campaign.status not in (
                WhatsAppBroadcastCampaign.STATUS_DRAFT,
                WhatsAppBroadcastCampaign.STATUS_SCHEDULED,
            ):
                return error_response(
                    message=f"Campaign is already in '{campaign.status}' status.",
                    error_code=str(ErrorCode.VALIDATION_ERROR),
                    http_status=status.HTTP_400_BAD_REQUEST,
                )
            campaign.status = WhatsAppBroadcastCampaign.STATUS_SENDING
            campaign.save(update_fields=["status", "updated_at"])
            schema_name = getattr(request.tenant, "schema_name", "")
            transaction.on_commit(
                lambda: dispatch_whatsapp_broadcast_campaign.delay(
                    schema_name, str(campaign.id)
                )
            )
        return success_response(
            data=_serialize_wa_campaign(campaign),
            message="Broadcast campaign queued for asynchronous delivery.",
            http_status=status.HTTP_202_ACCEPTED,
        )
