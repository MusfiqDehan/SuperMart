from django.urls import path

from apps.notifications.consumers import (
    PlatformRealtimeConsumer,
    TenantRealtimeConsumer,
)

websocket_urlpatterns = [
    path("ws/tenant/", TenantRealtimeConsumer.as_asgi()),
    path("ws/platform/", PlatformRealtimeConsumer.as_asgi()),
]
