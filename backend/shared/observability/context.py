"""Request, tenant, and user correlation context for logs, OTel spans, and Sentry."""

from __future__ import annotations

import re
import uuid
from typing import Any

import sentry_sdk
import structlog
from django.db import connection
from opentelemetry import trace

REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def resolve_request_id(header_value: str | None) -> str:
    candidate = (header_value or "").strip()
    if candidate and REQUEST_ID_RE.match(candidate):
        return candidate
    return uuid.uuid4().hex


def _extract_tenant_info(request: Any) -> tuple[str, str]:
    tenant = getattr(request, "tenant", None) or getattr(connection, "tenant", None)
    schema = (
        getattr(tenant, "schema_name", None)
        or getattr(connection, "schema_name", None)
        or "public"
    )
    tenant_id = str(getattr(tenant, "id", "") or "")
    return str(schema), tenant_id


def _extract_route(request: Any) -> str:
    resolver_match = getattr(request, "resolver_match", None)
    if resolver_match and getattr(resolver_match, "route", None):
        return "/" + str(resolver_match.route).lstrip("/")
    return str(getattr(request, "path", "") or "/")


def bind_request_context(request: Any, request_id: str) -> dict[str, Any]:
    """Bind request_id, tenant, and user identity to structlog, OTel, and Sentry."""
    schema, tenant_id = _extract_tenant_info(request)
    route = _extract_route(request)

    log_ctx: dict[str, Any] = {
        "request_id": request_id,
        "tenant": schema,
        "route": route,
    }
    if tenant_id:
        log_ctx["tenant_id"] = tenant_id

    user = getattr(request, "user", None)
    user_id = ""
    user_role = ""
    user_email = ""
    user_phone = ""
    if user is not None and getattr(user, "is_authenticated", False):
        user_id = str(getattr(user, "pk", "") or "")
        if user_id:
            log_ctx["user_id"] = user_id
        # Avoid invoking User.is_staff here — it triggers a PlatformUserRole SQL
        # query on every authenticated request. Derive role from validated JWT claims.
        auth_token = getattr(request, "auth", None)
        is_platform_claim = (
            bool(auth_token.get("platform_user"))
            if hasattr(auth_token, "get")
            else False
        )
        if is_platform_claim:
            user_role = "platform"
        elif getattr(user, "_cached_is_platform_superadmin", False):
            user_role = "superuser"
        else:
            user_role = "user"
        log_ctx["role"] = user_role
        user_email = str(getattr(user, "email", "") or "")
        user_phone = str(
            getattr(user, "phone", "") or getattr(user, "phone_number", "") or ""
        )

    structlog.contextvars.bind_contextvars(**log_ctx)

    # OTel spans: strict PII — internal IDs only, never email/phone.
    span = trace.get_current_span()
    if span is not None and span.is_recording():
        span.set_attribute("http.request_id", request_id)
        span.set_attribute("tenant.schema", schema)
        if tenant_id:
            span.set_attribute("tenant.id", tenant_id)
        if route:
            span.set_attribute("http.route", route)
        if user_id:
            span.set_attribute("enduser.id", user_id)
        if user_role:
            span.set_attribute("enduser.role", user_role)

    # Sentry (Q7 Moderate PII): include id + email/phone in user context for support.
    sentry_sdk.set_tag("tenant", schema)
    sentry_sdk.set_tag("request_id", request_id)
    if user_id or user_email:
        sentry_user: dict[str, Any] = {}
        if user_id:
            sentry_user["id"] = user_id
        if user_email:
            sentry_user["email"] = user_email
        if user_phone:
            sentry_user["phone"] = user_phone
        sentry_sdk.set_user(sentry_user)

    return log_ctx
