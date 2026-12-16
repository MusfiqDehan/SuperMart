"""
WSGI config for config project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.0/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

from shared.observability import bootstrap  # noqa: E402

bootstrap(os.environ.get("OTEL_SERVICE_NAME", "supermart-backend"))

application = get_wsgi_application()
