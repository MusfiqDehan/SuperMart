"""Tenant-isolated and Platform-scoped Django Channels WebSocket consumers."""

from __future__ import annotations

from http.cookies import SimpleCookie

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django_tenants.utils import get_public_schema_name, schema_context
from rest_framework_simplejwt.tokens import AccessToken

from apps.notifications.services import platform_group_name, tenant_group_name
from shared.auth import ACCESS_COOKIE, PLATFORM_ACCESS_COOKIE
from shared.observability.channels import TracedConsumerMixin


def _parse_cookies(scope) -> dict[str, str]:
    headers = dict(scope.get("headers") or [])
    raw = headers.get(b"cookie", b"").decode("utf-8", errors="ignore")
    cookie = SimpleCookie()
    cookie.load(raw)
    return {k: v.value for k, v in cookie.items()}


def _host_from_scope(scope) -> str:
    headers = dict(scope.get("headers") or [])
    raw = headers.get(b"host", b"").decode("utf-8", errors="ignore")
    return raw.split(":", 1)[0].strip().lower()


@database_sync_to_async
def _resolve_tenant_schema_for_host(host: str) -> str | None:
    from apps.tenancy.models import Domain

    with schema_context(get_public_schema_name()):
        dom = (
            Domain.objects.filter(domain__iexact=host)
            .select_related("tenant")
            .first()
        )
        if dom and dom.tenant and dom.tenant.allows_user_entry():
            return dom.tenant.schema_name
    return None


class TenantRealtimeConsumer(TracedConsumerMixin, AsyncJsonWebsocketConsumer):
    ws_consumer_kind = "tenant"
    group_name: str | None = None

    async def connect(self):
        cookies = _parse_cookies(self.scope)
        raw_token = cookies.get(ACCESS_COOKIE, "")
        if not raw_token:
            await self.close(code=4401)
            return
        try:
            token = AccessToken(raw_token)
            token_schema = str(token.get("tenant_schema") or "")
        except Exception:
            await self.close(code=4401)
            return

        if not token_schema or token_schema == get_public_schema_name():
            await self.close(code=4403)
            return

        host = _host_from_scope(self.scope)
        host_schema = await _resolve_tenant_schema_for_host(host)
        if host_schema and host_schema != token_schema:
            await self.close(code=4403)
            return

        self.group_name = tenant_group_name(token_schema)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send_json({"event": "connected", "data": {"scope": "tenant"}})

    async def disconnect(self, code):
        if self.group_name:
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if content.get("type") == "ping":
            await self.send_json({"event": "pong", "data": {}})

    async def realtime_event(self, event):
        await self.send_json(
            {"event": event.get("event", "notification"), "data": event.get("data", {})}
        )


class PlatformRealtimeConsumer(TracedConsumerMixin, AsyncJsonWebsocketConsumer):
    ws_consumer_kind = "platform"
    group_name: str | None = None

    async def connect(self):
        cookies = _parse_cookies(self.scope)
        raw_token = cookies.get(PLATFORM_ACCESS_COOKIE, "")
        if not raw_token:
            await self.close(code=4401)
            return
        try:
            token = AccessToken(raw_token)
            is_platform = bool(token.get("platform_user"))
        except Exception:
            await self.close(code=4401)
            return
        if not is_platform:
            await self.close(code=4403)
            return

        self.group_name = platform_group_name()
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send_json({"event": "connected", "data": {"scope": "platform"}})

    async def disconnect(self, code):
        if self.group_name:
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if content.get("type") == "ping":
            await self.send_json({"event": "pong", "data": {}})

    async def realtime_event(self, event):
        await self.send_json(
            {"event": event.get("event", "notification"), "data": event.get("data", {})}
        )
