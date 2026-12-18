from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from django.conf import settings
from django.db import connection
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django_tenants.utils import get_public_schema_name
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

_ALLOWED_PUSH_HOSTS = (
    "fcm.googleapis.com",
    "android.googleapis.com",
    "updates.push.services.mozilla.com",
    "updates-autopush.stage.mozaws.net",
    "web.push.apple.com",
)
_ALLOWED_PUSH_SUFFIXES = (
    ".push.apple.com",
    ".notify.windows.com",
    ".webpush.wns.windows.com",
    ".push.services.mozilla.com",
)


def validate_web_push_endpoint(endpoint: str) -> bool:
    """Validate that a Web Push subscription endpoint is a public HTTPS push service URL."""
    try:
        parsed = urlparse(endpoint)
    except Exception:
        return False
    if parsed.scheme != "https" or not parsed.hostname:
        return False
    if parsed.username or parsed.password or parsed.port not in (None, 443):
        return False
    host = parsed.hostname.strip().lower().rstrip(".")
    if not host:
        return False
    allowed = host in _ALLOWED_PUSH_HOSTS or any(
        host.endswith(suffix) for suffix in _ALLOWED_PUSH_SUFFIXES
    )
    if not allowed:
        return False
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_global and not (
            ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
        )
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        return True
    for info in infos:
        try:
            ip = ipaddress.ip_address(info[4][0])
            if not ip.is_global or ip.is_private or ip.is_loopback or ip.is_link_local:
                return False
        except ValueError:
            return False
    return True

from apps.notifications.models import Notification, PushSubscription
from shared.pagination import CursorPagination
from shared.responses import error_response, list_success_response, success_response
from shared.responses.error_codes import ErrorCode


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id",
            "event_type",
            "title",
            "body",
            "severity",
            "action_url",
            "payload",
            "is_read",
            "read_at",
            "created_at",
        ]


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = Notification.objects.filter(
            Q(recipient_user_id__isnull=True) | Q(recipient_user_id=request.user.id)
        ).order_by("-created_at", "-pk")
        unread_only = str(request.query_params.get("unread") or "").lower() in {"1", "true"}
        if unread_only:
            qs = qs.filter(is_read=False)
        unread_count = Notification.objects.filter(
            Q(recipient_user_id__isnull=True) | Q(recipient_user_id=request.user.id),
            is_read=False,
        ).count()
        paginator = CursorPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        items = NotificationSerializer(page if page is not None else qs[:50], many=True).data
        pagination = paginator.get_pagination_metadata() if page is not None else None
        return list_success_response(
            items=items,
            pagination=pagination,
            meta={"unread_count": unread_count},
            message="Notifications retrieved.",
        )


class NotificationMarkReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        note = get_object_or_404(
            Notification.objects.filter(
                Q(recipient_user_id__isnull=True) | Q(recipient_user_id=request.user.id)
            ),
            pk=pk,
        )
        note.is_read = True
        note.read_at = timezone.now()
        note.save(update_fields=["is_read", "read_at", "updated_at"])
        return success_response(
            data=NotificationSerializer(note).data, message="Notification marked as read."
        )


class NotificationMarkAllReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        count = Notification.objects.filter(
            Q(recipient_user_id__isnull=True) | Q(recipient_user_id=request.user.id),
            is_read=False,
        ).update(is_read=True, read_at=timezone.now())
        return success_response(
            data={"updated_count": count}, message="All notifications marked as read."
        )


class PushVapidPublicKeyView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        public_key = getattr(settings, "VAPID_PUBLIC_KEY", "") or ""
        return success_response(
            data={"enabled": bool(public_key), "public_key": public_key},
            message="VAPID configuration retrieved.",
        )


class PushSubscribeView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        endpoint = str(request.data.get("endpoint") or "").strip()
        keys = request.data.get("keys") or {}
        p256dh = str(keys.get("p256dh") or "").strip()
        auth = str(keys.get("auth") or "").strip()
        if not endpoint or not p256dh or not auth:
            return error_response(
                message="endpoint and keys (p256dh, auth) are required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        if not validate_web_push_endpoint(endpoint):
            return error_response(
                message="Invalid or disallowed Web Push endpoint URL.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )

        actor_type = PushSubscription.ACTOR_STAFF
        actor_id = None
        if getattr(request, "user", None) and request.user.is_authenticated:
            actor_id = request.user.id
            if getattr(connection, "schema_name", "") == get_public_schema_name():
                actor_type = PushSubscription.ACTOR_PLATFORM
            else:
                actor_type = PushSubscription.ACTOR_STAFF
        else:
            from apps.ecommerce.auth import get_account_from_request

            account = get_account_from_request(request)
            if account is None:
                return error_response(
                    message="Authentication required to subscribe to push notifications.",
                    error_code=str(ErrorCode.AUTHENTICATION_REQUIRED),
                    http_status=401,
                )
            actor_type = PushSubscription.ACTOR_CUSTOMER
            actor_id = account.id

        sub, _ = PushSubscription.objects.update_or_create(
            endpoint=endpoint,
            defaults={
                "actor_type": actor_type,
                "actor_id": actor_id,
                "p256dh": p256dh,
                "auth": auth,
                "user_agent": str(request.META.get("HTTP_USER_AGENT") or "")[:300],
                "is_active": True,
                "is_published": True,
            },
        )
        return success_response(
            data={"id": str(sub.id), "endpoint": sub.endpoint, "is_active": sub.is_active},
            message="Push subscription saved.",
            http_status=status.HTTP_201_CREATED,
        )


class PushUnsubscribeView(APIView):
    permission_classes = [AllowAny]

    def delete(self, request):
        endpoint = str(
            request.query_params.get("endpoint")
            or (request.data.get("endpoint") if isinstance(request.data, dict) else "")
            or ""
        ).strip()
        if not endpoint:
            return error_response(
                message="endpoint is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        actor_id = None
        if getattr(request, "user", None) and request.user.is_authenticated:
            actor_id = request.user.id
        else:
            from apps.ecommerce.auth import get_account_from_request

            account = get_account_from_request(request)
            if account is not None:
                actor_id = account.id
        if actor_id is None:
            return error_response(
                message="Authentication required to unsubscribe from push notifications.",
                error_code=str(ErrorCode.AUTHENTICATION_REQUIRED),
                http_status=401,
            )
        PushSubscription.objects.filter(endpoint=endpoint, actor_id=actor_id).delete()
        return success_response(data={}, message="Push subscription removed.")
