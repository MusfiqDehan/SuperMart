"""ASGI config supporting both Django HTTP and Django Channels WebSockets."""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

from shared.observability import bootstrap  # noqa: E402
from shared.observability.otel import wrap_asgi_application  # noqa: E402

bootstrap(os.environ.get("OTEL_SERVICE_NAME", "supermart-backend"))

django_asgi_app = wrap_asgi_application(get_asgi_application())

try:
    from channels.routing import ProtocolTypeRouter, URLRouter
    from channels.security.websocket import AllowedHostsOriginValidator
    from apps.notifications.routing import websocket_urlpatterns

    application = ProtocolTypeRouter(
        {
            "http": django_asgi_app,
            "websocket": AllowedHostsOriginValidator(URLRouter(websocket_urlpatterns)),
        }
    )
except ImportError:
    application = django_asgi_app
