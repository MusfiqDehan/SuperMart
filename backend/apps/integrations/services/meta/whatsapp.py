"""Meta WhatsApp Business Cloud API service: profile preview, messaging, templates, broadcasts & order alerts."""

from __future__ import annotations

import logging
import re
from typing import Any

from django.core.cache import cache
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.integrations.models import (
    MetaChannelRoute,
    MetaConversationThread,
    MetaMessage,
    TenantIntegrationConfig,
    WhatsAppBroadcastCampaign,
    WhatsAppTemplate,
)
from apps.integrations.registry import SLUG_WHATSAPP
from apps.integrations.services.gating import (
    is_plugin_runtime_ready,
    resolve_meta_app_credentials,
)
from apps.integrations.services.meta.client import (
    clear_meta_channel_route,
    meta_graph_request,
    register_meta_channel_route,
)

logger = logging.getLogger(__name__)
WA_PREVIEW_CACHE_PREFIX = "supermart:wa_preview:"


def invalidate_whatsapp_preview_cache(schema_name: str) -> None:
    cache.delete(f"{WA_PREVIEW_CACHE_PREFIX}{schema_name}")


def normalize_whatsapp_phone(raw: str) -> str:
    """Normalize a phone number to WhatsApp E.164 digits-only format (defaulting BD 01x -> 8801x)."""
    digits = re.sub(r"[^\d]", "", str(raw or "").strip())
    if digits.startswith("01") and len(digits) == 11:
        digits = f"88{digits}"
    return digits


def _fetch_whatsapp_profile(
    *, phone_number_id: str, waba_id: str, access_token: str, version: str = "v21.0"
) -> dict[str, Any]:
    phone_meta = meta_graph_request(
        "GET",
        phone_number_id,
        access_token=access_token,
        version=version,
        query={
            "fields": "id,display_phone_number,verified_name,quality_rating,messaging_limit_tier,code_verification_status"
        },
    )
    if not phone_meta.get("id"):
        raise ValueError("Could not verify WhatsApp Phone Number ID with the supplied token.")

    biz_profile: dict[str, Any] = {}
    try:
        bp_resp = meta_graph_request(
            "GET",
            f"{phone_number_id}/whatsapp_business_profile",
            access_token=access_token,
            version=version,
            query={
                "fields": "about,address,description,email,profile_picture_url,websites,vertical"
            },
        )
        rows = bp_resp.get("data") or []
        if rows and isinstance(rows[0], dict):
            biz_profile = rows[0]
    except Exception:
        biz_profile = {}

    websites = biz_profile.get("websites") if isinstance(biz_profile.get("websites"), list) else []
    display_phone = str(phone_meta.get("display_phone_number") or "").strip()
    digits = normalize_whatsapp_phone(display_phone)

    return {
        "phone_number_id": str(phone_meta.get("id") or phone_number_id),
        "waba_id": str(waba_id or "").strip(),
        "verified_name": str(phone_meta.get("verified_name") or ""),
        "display_phone_number": display_phone,
        "quality_rating": str(phone_meta.get("quality_rating") or "GREEN"),
        "messaging_limit_tier": str(phone_meta.get("messaging_limit_tier") or "TIER_1K"),
        "about": str(biz_profile.get("about") or ""),
        "description": str(biz_profile.get("description") or ""),
        "address": str(biz_profile.get("address") or ""),
        "email": str(biz_profile.get("email") or ""),
        "vertical": str(biz_profile.get("vertical") or "RETAIL"),
        "websites": websites,
        "profile_picture_url": str(biz_profile.get("profile_picture_url") or ""),
        "wa_me_url": f"https://wa.me/{digits}" if digits else "",
        "synced_at": timezone.now().isoformat(),
    }


def connect_whatsapp_account(
    *,
    tenant,
    waba_id: str,
    phone_number_id: str,
    access_token: str,
    display_phone_number: str = "",
    actor=None,
    connection_mode: str = "manual",
) -> dict[str, Any]:
    creds = resolve_meta_app_credentials(SLUG_WHATSAPP)
    version = creds["graph_api_version"] or "v21.0"
    profile = _fetch_whatsapp_profile(
        phone_number_id=phone_number_id.strip(),
        waba_id=waba_id.strip(),
        access_token=access_token.strip(),
        version=version,
    )
    resolved_phone_id = profile["phone_number_id"]

    register_meta_channel_route(
        tenant=tenant,
        channel=MetaChannelRoute.CHANNEL_WHATSAPP,
        external_id=resolved_phone_id,
        waba_id=waba_id.strip(),
        display_name=profile["verified_name"] or profile["display_phone_number"],
    )

    with schema_context(tenant.schema_name):
        cfg, _ = TenantIntegrationConfig.objects.get_or_create(slug=SLUG_WHATSAPP)
        pub = dict(cfg.public_config or {})
        pub.update(
            {
                "waba_id": waba_id.strip(),
                "phone_number_id": resolved_phone_id,
                "display_phone_number": display_phone_number.strip()
                or profile["display_phone_number"],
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
        cfg.last_test_message = f"Connected to WhatsApp '{profile['verified_name'] or resolved_phone_id}'."
        if actor is not None and getattr(actor, "is_authenticated", False):
            cfg.updated_by = actor
        cfg.save()

    invalidate_whatsapp_preview_cache(tenant.schema_name)
    # Best-effort initial template sync
    try:
        sync_whatsapp_templates(tenant=tenant)
    except Exception:
        pass
    return profile


def disconnect_whatsapp_account(*, tenant, actor=None) -> None:
    clear_meta_channel_route(tenant=tenant, channel=MetaChannelRoute.CHANNEL_WHATSAPP)
    with schema_context(tenant.schema_name):
        cfg = TenantIntegrationConfig.objects.filter(slug=SLUG_WHATSAPP).first()
        if cfg is not None:
            cfg.is_enabled = False
            pub = dict(cfg.public_config or {})
            pub.pop("waba_id", None)
            pub.pop("phone_number_id", None)
            pub.pop("profile_snapshot", None)
            cfg.public_config = pub
            cfg.set_secrets({})
            if actor is not None and getattr(actor, "is_authenticated", False):
                cfg.updated_by = actor
            cfg.save()
    invalidate_whatsapp_preview_cache(tenant.schema_name)


def _require_whatsapp_creds(tenant) -> tuple[str, str, str, str, TenantIntegrationConfig]:
    ready, cfg = is_plugin_runtime_ready(tenant, SLUG_WHATSAPP)
    if not ready or cfg is None:
        raise ValueError("WhatsApp Business is not connected or enabled for this workspace.")
    pub = cfg.public_config or {}
    sec = cfg.get_secrets()
    waba_id = str(pub.get("waba_id") or "").strip()
    phone_id = str(pub.get("phone_number_id") or "").strip()
    token = str(sec.get("access_token") or "").strip()
    if not waba_id or not phone_id or not token:
        raise ValueError("WhatsApp Business credentials are incomplete.")
    version = resolve_meta_app_credentials(SLUG_WHATSAPP)["graph_api_version"] or "v21.0"
    return waba_id, phone_id, token, version, cfg


def get_whatsapp_live_preview(*, tenant, force_refresh: bool = False) -> dict[str, Any]:
    ready, cfg = is_plugin_runtime_ready(tenant, SLUG_WHATSAPP)
    creds = resolve_meta_app_credentials(SLUG_WHATSAPP)
    if not ready or cfg is None:
        return {
            "connected": False,
            "oauth_available": bool(creds["app_id"] and creds["app_secret"]),
            "profile": None,
            "templates_count": 0,
            "approved_templates_count": 0,
            "unread_messages": 0,
            "notifications": {
                "enable_order_notifications": True,
                "order_confirmed_template": "order_confirmation",
                "order_shipped_template": "order_shipped",
            },
            "storefront_widget": {
                "show_storefront_widget": False,
                "storefront_cta_label": "Chat on WhatsApp",
                "storefront_prefill_message": "Hi! I have a question about your store.",
            },
        }

    cache_key = f"{WA_PREVIEW_CACHE_PREFIX}{tenant.schema_name}"
    cached_remote = None if force_refresh else cache.get(cache_key)
    waba_id, phone_id, token, version, cfg = _require_whatsapp_creds(tenant)
    pub = cfg.public_config or {}

    if not isinstance(cached_remote, dict):
        profile = _fetch_whatsapp_profile(
            phone_number_id=phone_id,
            waba_id=waba_id,
            access_token=token,
            version=version,
        )
        with schema_context(tenant.schema_name):
            pub_copy = dict(cfg.public_config or {})
            pub_copy["profile_snapshot"] = profile
            if not pub_copy.get("display_phone_number") and profile.get("display_phone_number"):
                pub_copy["display_phone_number"] = profile["display_phone_number"]
            cfg.public_config = pub_copy
            cfg.save(update_fields=["public_config", "updated_at"])
        cached_remote = {
            "profile": profile,
            "synced_at": timezone.now().isoformat(),
        }
        cache.set(cache_key, cached_remote, timeout=120)

    with schema_context(tenant.schema_name):
        templates_count = WhatsAppTemplate.objects.count()
        approved_templates_count = WhatsAppTemplate.objects.filter(
            status=WhatsAppTemplate.STATUS_APPROVED
        ).count()
        unread_messages = MetaConversationThread.objects.filter(
            channel=MetaConversationThread.CHANNEL_WHATSAPP,
            unread_count__gt=0,
        ).count()

    return {
        "connected": True,
        "oauth_available": bool(creds["app_id"] and creds["app_secret"]),
        "connection_mode": str(pub.get("connection_mode") or "manual"),
        **cached_remote,
        "templates_count": templates_count,
        "approved_templates_count": approved_templates_count,
        "unread_messages": unread_messages,
        "notifications": {
            "enable_order_notifications": bool(pub.get("enable_order_notifications", True)),
            "order_confirmed_template": str(
                pub.get("order_confirmed_template") or "order_confirmation"
            ),
            "order_shipped_template": str(
                pub.get("order_shipped_template") or "order_shipped"
            ),
        },
        "storefront_widget": {
            "show_storefront_widget": bool(pub.get("show_storefront_widget", False)),
            "storefront_cta_label": str(
                pub.get("storefront_cta_label") or "Chat on WhatsApp"
            ),
            "storefront_prefill_message": str(
                pub.get("storefront_prefill_message")
                or "Hi! I have a question about your store."
            ),
        },
    }


def update_whatsapp_profile(*, tenant, data: dict[str, Any], actor=None) -> dict[str, Any]:
    _waba_id, phone_id, token, version, cfg = _require_whatsapp_creds(tenant)
    graph_body: dict[str, Any] = {"messaging_product": "whatsapp"}
    has_graph_changes = False
    for field in ("about", "address", "description", "email", "vertical"):
        if field in data and data[field] is not None:
            graph_body[field] = str(data[field]).strip()
            has_graph_changes = True
    if "websites" in data and isinstance(data["websites"], list):
        graph_body["websites"] = [str(w).strip() for w in data["websites"][:2] if str(w).strip()]
        has_graph_changes = True

    if has_graph_changes:
        meta_graph_request(
            "POST",
            f"{phone_id}/whatsapp_business_profile",
            access_token=token,
            version=version,
            json_body=graph_body,
        )

    with schema_context(tenant.schema_name):
        pub = dict(cfg.public_config or {})
        for key in (
            "display_phone_number",
            "enable_order_notifications",
            "order_confirmed_template",
            "order_shipped_template",
            "show_storefront_widget",
            "storefront_cta_label",
            "storefront_prefill_message",
        ):
            if key in data and data[key] is not None:
                pub[key] = data[key]
        cfg.public_config = pub
        if actor is not None and getattr(actor, "is_authenticated", False):
            cfg.updated_by = actor
        cfg.save(update_fields=["public_config", "updated_by", "updated_at"])

    invalidate_whatsapp_preview_cache(tenant.schema_name)
    return get_whatsapp_live_preview(tenant=tenant, force_refresh=True)


def send_whatsapp_text_message(*, tenant, to_phone: str, text: str) -> dict[str, Any]:
    _waba_id, phone_id, token, version, _cfg = _require_whatsapp_creds(tenant)
    digits = normalize_whatsapp_phone(to_phone)
    if not digits:
        raise ValueError("Recipient phone number is required.")
    return meta_graph_request(
        "POST",
        f"{phone_id}/messages",
        access_token=token,
        version=version,
        json_body={
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": digits,
            "type": "text",
            "text": {"preview_url": True, "body": text.strip()[:4096]},
        },
    )


def send_whatsapp_template_message(
    *,
    tenant,
    to_phone: str,
    template_name: str,
    language: str = "en_US",
    body_params: list[str] | None = None,
) -> dict[str, Any]:
    _waba_id, phone_id, token, version, _cfg = _require_whatsapp_creds(tenant)
    digits = normalize_whatsapp_phone(to_phone)
    if not digits:
        raise ValueError("Recipient phone number is required.")
    template_obj: dict[str, Any] = {
        "name": template_name.strip(),
        "language": {"code": language.strip() or "en_US"},
    }
    if body_params:
        template_obj["components"] = [
            {
                "type": "body",
                "parameters": [{"type": "text", "text": str(p)} for p in body_params],
            }
        ]
    return meta_graph_request(
        "POST",
        f"{phone_id}/messages",
        access_token=token,
        version=version,
        json_body={
            "messaging_product": "whatsapp",
            "to": digits,
            "type": "template",
            "template": template_obj,
        },
    )


def sync_whatsapp_templates(*, tenant) -> list[WhatsAppTemplate]:
    """Pull approved/pending Meta Message Templates from WABA into tenant DB."""
    waba_id, _phone_id, token, version, _cfg = _require_whatsapp_creds(tenant)
    resp = meta_graph_request(
        "GET",
        f"{waba_id}/message_templates",
        access_token=token,
        version=version,
        query={"limit": 100},
    )
    now = timezone.now()
    synced: list[WhatsAppTemplate] = []
    with schema_context(tenant.schema_name):
        for row in resp.get("data") or []:
            name = str(row.get("name") or "").strip()
            lang = str(row.get("language") or "en_US").strip()
            if not name:
                continue
            tpl, _ = WhatsAppTemplate.objects.update_or_create(
                name=name,
                language=lang,
                defaults={
                    "external_template_id": str(row.get("id") or ""),
                    "category": str(row.get("category") or "UTILITY").upper(),
                    "status": str(row.get("status") or "PENDING").upper(),
                    "components": row.get("components")
                    if isinstance(row.get("components"), list)
                    else [],
                    "last_synced_at": now,
                    "is_published": True,
                },
            )
            synced.append(tpl)
    return synced


def create_whatsapp_template(
    *,
    tenant,
    name: str,
    category: str,
    language: str,
    body_text: str,
    header_text: str = "",
    footer_text: str = "",
) -> WhatsAppTemplate:
    """Submit a new Meta WhatsApp Message Template for approval and cache locally."""
    waba_id, _phone_id, token, version, _cfg = _require_whatsapp_creds(tenant)
    clean_name = re.sub(r"[^a-z0-9_]", "_", name.strip().lower()).strip("_")
    if not clean_name:
        raise ValueError("Template name must contain lowercase letters, numbers, or underscores.")
    components: list[dict[str, Any]] = []
    if header_text.strip():
        components.append({"type": "HEADER", "format": "TEXT", "text": header_text.strip()[:60]})
    components.append({"type": "BODY", "text": body_text.strip()[:1024]})
    if footer_text.strip():
        components.append({"type": "FOOTER", "text": footer_text.strip()[:60]})

    resp = meta_graph_request(
        "POST",
        f"{waba_id}/message_templates",
        access_token=token,
        version=version,
        json_body={
            "name": clean_name,
            "category": (category or "UTILITY").upper(),
            "language": (language or "en_US").strip(),
            "components": components,
        },
    )
    with schema_context(tenant.schema_name):
        tpl, _ = WhatsAppTemplate.objects.update_or_create(
            name=clean_name,
            language=(language or "en_US").strip(),
            defaults={
                "external_template_id": str(resp.get("id") or ""),
                "category": (category or "UTILITY").upper(),
                "status": str(resp.get("status") or "PENDING").upper(),
                "components": components,
                "last_synced_at": timezone.now(),
                "is_published": True,
            },
        )
        return tpl


def execute_whatsapp_broadcast_campaign(*, tenant, campaign_id) -> WhatsAppBroadcastCampaign:
    """Send a WhatsApp template campaign to target recipients and track sent/failed counts."""
    from apps.inventory.models import Customer

    with schema_context(tenant.schema_name):
        campaign = (
            WhatsAppBroadcastCampaign.objects.select_related("template")
            .filter(pk=campaign_id)
            .first()
        )
        if campaign is None:
            raise ValueError("Broadcast campaign not found.")
        if campaign.template.status != WhatsAppTemplate.STATUS_APPROVED:
            raise ValueError("Only APPROVED WhatsApp templates can be broadcast.")

        target_filter = campaign.target_filter or {}
        phones: list[str] = []
        custom_phones = target_filter.get("phones")
        if isinstance(custom_phones, list) and custom_phones:
            phones = [normalize_whatsapp_phone(p) for p in custom_phones if normalize_whatsapp_phone(p)]
        else:
            qs = Customer.objects.exclude(phone="").exclude(phone__isnull=True)
            phones = list(
                dict.fromkeys(
                    normalize_whatsapp_phone(p)
                    for p in qs.values_list("phone", flat=True)[:500]
                    if normalize_whatsapp_phone(p)
                )
            )

        campaign.status = WhatsAppBroadcastCampaign.STATUS_SENDING
        campaign.total_recipients = len(phones)
        campaign.sent_count = 0
        campaign.failed_count = 0
        campaign.save(
            update_fields=[
                "status",
                "total_recipients",
                "sent_count",
                "failed_count",
                "updated_at",
            ]
        )

    sent = 0
    failed = 0
    for phone in phones:
        try:
            resp = send_whatsapp_template_message(
                tenant=tenant,
                to_phone=phone,
                template_name=campaign.template.name,
                language=campaign.template.language,
                body_params=[str(v) for v in (campaign.body_variables or [])],
            )
            sent += 1
            # Log in unified inbox thread for visibility
            with schema_context(tenant.schema_name):
                thread, _ = MetaConversationThread.objects.get_or_create(
                    channel=MetaConversationThread.CHANNEL_WHATSAPP,
                    external_user_id=phone,
                    defaults={"sender_handle": f"+{phone}", "is_published": True},
                )
                mid = str(((resp.get("messages") or [{}])[0]).get("id") or "")
                now = timezone.now()
                MetaMessage.objects.create(
                    thread=thread,
                    external_mid=mid,
                    direction=MetaMessage.DIR_TEMPLATE,
                    message_type=MetaMessage.TYPE_TEMPLATE,
                    text=f"[Template: {campaign.template.name}]",
                    delivery_status=MetaMessage.DELIVERY_SENT,
                    sent_at=now,
                    is_published=True,
                )
                thread.last_message_preview = f"[Template: {campaign.template.name}]"
                thread.last_message_at = now
                thread.save(
                    update_fields=["last_message_preview", "last_message_at", "updated_at"]
                )
        except Exception:
            failed += 1

    with schema_context(tenant.schema_name):
        campaign.sent_count = sent
        campaign.failed_count = failed
        campaign.status = (
            WhatsAppBroadcastCampaign.STATUS_FAILED
            if sent == 0 and failed > 0
            else WhatsAppBroadcastCampaign.STATUS_COMPLETED
        )
        campaign.completed_at = timezone.now()
        campaign.save(
            update_fields=[
                "sent_count",
                "failed_count",
                "status",
                "completed_at",
                "updated_at",
            ]
        )
        return campaign


def send_whatsapp_order_alert(
    *,
    tenant,
    event_kind: str,
    customer_phone: str,
    order_number: str,
    customer_name: str = "",
    total_display: str = "",
    courier_name: str = "",
    tracking_code: str = "",
) -> bool:
    """Send an automated WhatsApp utility template alert on order confirmation or courier dispatch."""
    ready, cfg = is_plugin_runtime_ready(tenant, SLUG_WHATSAPP)
    if not ready or cfg is None:
        return False
    pub = cfg.public_config or {}
    if not pub.get("enable_order_notifications", True):
        return False
    phone = normalize_whatsapp_phone(customer_phone)
    if not phone:
        return False

    if event_kind == "order_confirmed":
        tpl_name = str(pub.get("order_confirmed_template") or "order_confirmation").strip()
        params = [customer_name or "Customer", order_number, total_display or ""]
    elif event_kind == "order_shipped":
        tpl_name = str(pub.get("order_shipped_template") or "order_shipped").strip()
        params = [
            customer_name or "Customer",
            order_number,
            courier_name or "Courier",
            tracking_code or "",
        ]
    else:
        return False

    if not tpl_name:
        return False
    try:
        resp = send_whatsapp_template_message(
            tenant=tenant,
            to_phone=phone,
            template_name=tpl_name,
            body_params=[p for p in params if p != ""],
        )
        with schema_context(tenant.schema_name):
            thread, _ = MetaConversationThread.objects.get_or_create(
                channel=MetaConversationThread.CHANNEL_WHATSAPP,
                external_user_id=phone,
                defaults={
                    "sender_name": customer_name[:255],
                    "sender_handle": f"+{phone}",
                    "is_published": True,
                },
            )
            mid = str(((resp.get("messages") or [{}])[0]).get("id") or "")
            now = timezone.now()
            summary = (
                f"Order {order_number} confirmed ({total_display})"
                if event_kind == "order_confirmed"
                else f"Order {order_number} dispatched via {courier_name} (Tracking: {tracking_code})"
            )
            MetaMessage.objects.create(
                thread=thread,
                external_mid=mid,
                direction=MetaMessage.DIR_TEMPLATE,
                message_type=MetaMessage.TYPE_TEMPLATE,
                text=summary,
                delivery_status=MetaMessage.DELIVERY_SENT,
                sent_at=now,
                is_published=True,
            )
            thread.last_message_preview = summary[:500]
            thread.last_message_at = now
            thread.save(update_fields=["last_message_preview", "last_message_at", "updated_at"])
        return True
    except Exception:
        logger.debug("WhatsApp order alert skipped for %s (%s)", order_number, event_kind, exc_info=True)
        return False


def test_whatsapp_config(*, public_config: dict[str, Any], secrets_dict: dict[str, Any]) -> dict[str, Any]:
    waba_id = str(public_config.get("waba_id") or "").strip()
    phone_id = str(public_config.get("phone_number_id") or "").strip()
    token = str(secrets_dict.get("access_token") or "").strip()
    if not waba_id or not phone_id or not token:
        raise ValueError("WABA ID, Phone Number ID, and Access Token are required.")
    version = resolve_meta_app_credentials(SLUG_WHATSAPP)["graph_api_version"] or "v21.0"
    profile = _fetch_whatsapp_profile(
        phone_number_id=phone_id, waba_id=waba_id, access_token=token, version=version
    )
    return {
        "ok": True,
        "message": (
            f"WhatsApp Business '{profile['verified_name'] or profile['display_phone_number']}' "
            f"verified (Quality: {profile['quality_rating']})."
        ),
        "profile": profile,
        "checked_at": timezone.now().isoformat(),
    }
