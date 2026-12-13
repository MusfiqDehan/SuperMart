"""Gmail SMTP email backend resolver and live connectivity tester."""

from __future__ import annotations

from email.utils import formataddr
from typing import Any

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, get_connection
from django.utils import timezone
from django_tenants.utils import schema_context

from apps.integrations.registry import SLUG_GMAIL_SMTP
from apps.integrations.services.gating import (
    is_platform_plugin_ready,
    is_plugin_runtime_ready,
)

GMAIL_SMTP_HOST = "smtp.gmail.com"
GMAIL_SMTP_PORT = 587


def _build_gmail_connection(email: str, app_password: str, timeout: int = 15):
    return get_connection(
        backend="django.core.mail.backends.smtp.EmailBackend",
        host=GMAIL_SMTP_HOST,
        port=GMAIL_SMTP_PORT,
        username=email,
        password=app_password,
        use_tls=True,
        use_ssl=False,
        timeout=timeout,
    )


def _format_from(email: str, from_name: str = "") -> str:
    clean_name = (from_name or "").strip()
    return formataddr((clean_name, email)) if clean_name else email


def resolve_smtp_for_email_item(tenant=None) -> tuple[Any | None, str, list[str]]:
    """Return (email_connection_or_None, from_email, reply_to_list).

    Priority:
    1. Tenant's own Gmail SMTP (iff tenant is entitled via 4-layer gate AND active & configured)
    2. Platform's configured Gmail SMTP (iff active & configured)
    3. Default Django EMAIL_* settings (returns connection=None so Django uses default backend)
    """
    if tenant is not None:
        try:
            with schema_context(tenant.schema_name):
                ready, tcfg = is_plugin_runtime_ready(tenant, SLUG_GMAIL_SMTP)
                if ready and tcfg is not None:
                    pub = tcfg.public_config or {}
                    sec = tcfg.get_secrets()
                    addr = str(pub.get("email", "")).strip()
                    pwd = sec.get("app_password", "")
                    if addr and pwd:
                        conn = _build_gmail_connection(addr, pwd)
                        from_addr = _format_from(addr, str(pub.get("from_name", "") or tenant.name))
                        reply_to = [str(pub["reply_to"]).strip()] if pub.get("reply_to") else []
                        return conn, from_addr, reply_to
        except Exception:
            pass

    try:
        p_ready, pcfg = is_platform_plugin_ready(SLUG_GMAIL_SMTP)
        if p_ready and pcfg is not None:
            pub = pcfg.public_config or {}
            sec = pcfg.get_secrets()
            addr = str(pub.get("email", "")).strip()
            pwd = sec.get("app_password", "")
            if addr and pwd:
                conn = _build_gmail_connection(addr, pwd)
                from_addr = _format_from(addr, str(pub.get("from_name", "") or "SuperMart"))
                reply_to = [str(pub["reply_to"]).strip()] if pub.get("reply_to") else []
                return conn, from_addr, reply_to
    except Exception:
        pass

    default_from = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@example.com")
    return None, default_from, []


def test_gmail_smtp_config(
    *,
    public_config: dict[str, Any],
    secrets_dict: dict[str, str],
    test_recipient: str = "",
) -> dict[str, Any]:
    """Open an authenticated STARTTLS SMTP session to Gmail and optionally send a test email."""
    addr = str(public_config.get("email", "")).strip()
    pwd = str(secrets_dict.get("app_password", "")).strip().replace(" ", "")
    from_name = str(public_config.get("from_name", "") or "SuperMart").strip()
    reply_to = str(public_config.get("reply_to", "")).strip()

    if not addr or "@" not in addr:
        raise ValueError("A valid Gmail / Google Workspace email address is required.")
    if not pwd:
        raise ValueError("Google App Password is required.")

    conn = _build_gmail_connection(addr, pwd, timeout=15)
    try:
        opened = conn.open()
        if not opened:
            raise ValueError("Could not open SMTP connection to smtp.gmail.com:587.")
        recipient = (test_recipient or "").strip()
        if recipient:
            msg = EmailMultiAlternatives(
                subject=f"{from_name} — Gmail SMTP Test Successful",
                body=(
                    f"This is a test email from {from_name} via SuperMart Gmail SMTP integration.\n"
                    f"Sent at: {timezone.now().isoformat()}"
                ),
                from_email=_format_from(addr, from_name),
                to=[recipient],
                reply_to=[reply_to] if reply_to else None,
                connection=conn,
            )
            msg.send(fail_silently=False)
            return {
                "ok": True,
                "message": f"Authenticated with smtp.gmail.com and delivered test email to {recipient}.",
                "checked_at": timezone.now().isoformat(),
            }
        return {
            "ok": True,
            "message": f"Successfully authenticated {addr} with smtp.gmail.com:587 (STARTTLS).",
            "checked_at": timezone.now().isoformat(),
        }
    finally:
        try:
            conn.close()
        except Exception:
            pass
