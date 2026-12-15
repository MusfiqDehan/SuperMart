"""Sentry Cloud SDK initialization for Django and Celery error tracking."""

from __future__ import annotations

import logging
import os

import sentry_sdk
from sentry_sdk.integrations.celery import CeleryIntegration
from sentry_sdk.integrations.django import DjangoIntegration
from sentry_sdk.integrations.logging import LoggingIntegration

from shared.observability.scrub import scrub_sentry_event

_SENTRY_INITIALIZED = False


def init_sentry(service_name: str, *, force: bool = False) -> bool:
    """Initialize Sentry for error tracking (traces live in Tempo, not Sentry)."""
    global _SENTRY_INITIALIZED
    if _SENTRY_INITIALIZED and not force:
        return False

    dsn = os.environ.get("SENTRY_DSN", "").strip()
    if not dsn:
        return False

    environment = (
        os.environ.get("SENTRY_ENVIRONMENT")
        or os.environ.get("DEPLOY_ENV")
        or "local"
    ).strip()
    release = (
        os.environ.get("SENTRY_RELEASE")
        or os.environ.get("IMAGE_TAG")
        or "dev"
    ).strip()

    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        release=release,
        # Performance tracing is handled by OpenTelemetry -> Tempo.
        traces_sample_rate=0.0,
        send_default_pii=False,
        before_send=scrub_sentry_event,
        integrations=[
            DjangoIntegration(),
            CeleryIntegration(monitor_beat_tasks=False),
            LoggingIntegration(
                level=logging.INFO,
                event_level=logging.ERROR,
            ),
        ],
    )
    sentry_sdk.set_tag("service", service_name)
    _SENTRY_INITIALIZED = True
    return True
