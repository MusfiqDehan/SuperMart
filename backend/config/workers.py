"""Gunicorn worker class for serving the Django ASGI app under uvicorn."""

import os

from uvicorn_worker import UvicornWorker


class DjangoUvicornWorker(UvicornWorker):
    """Uvicorn worker tuned for a plain Django ASGI application.

    Django's ``get_asgi_application()`` implements the http (and websocket, via
    Channels) scopes only -- it has no lifespan handler. Uvicorn probes for the
    lifespan protocol on startup, gets no handler, and logs

        ASGI 'lifespan' protocol appears unsupported.

    once per worker. Nothing is wrong, but the message is noise on every boot, so
    tell uvicorn up front not to attempt lifespan.

    ``loop``/``http`` repeat the defaults from the base class because assigning
    CONFIG_KWARGS replaces the parent's mapping rather than merging with it.
    """

    CONFIG_KWARGS = {
        "loop": "auto",
        "http": "auto",
        "lifespan": "off",
        "proxy_headers": True,
        "forwarded_allow_ips": os.environ.get("UVICORN_FORWARDED_ALLOW_IPS", "*"),
    }
