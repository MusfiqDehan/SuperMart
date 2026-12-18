from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse

logger = logging.getLogger(__name__)


def tenant_health(request):
    tenant = getattr(connection, "tenant", None)
    schema_name = connection.schema_name

    return JsonResponse(
        {
            "ok": True,
            "schema_name": schema_name,
            "tenant_name": getattr(tenant, "name", None),
            "host": request.get_host(),
            "scope": "public" if schema_name == "public" else "tenant",
        }
    )


def _check_database() -> dict:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return {"ok": True}
    finally:
        # Close the thread-local DB connection so probe threads never leak sockets.
        connection.close()


def _check_redis() -> dict:
    cache.set("_health_probe", "1", 5)
    if cache.get("_health_probe") != "1":
        raise RuntimeError("Redis read/write probe failed")
    return {"ok": True}


def _run_with_timeout(fn, timeout_seconds: float) -> dict:
    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(fn)
    try:
        return future.result(timeout=timeout_seconds)
    except FuturesTimeoutError as exc:
        future.cancel()
        raise TimeoutError(
            f"{fn.__name__} timed out after {timeout_seconds}s"
        ) from exc
    finally:
        # Never block indefinitely waiting for a hung probe thread on shutdown.
        executor.shutdown(wait=False, cancel_futures=True)


def readiness_health(request):
    timeout_seconds = float(getattr(settings, "READINESS_CHECK_TIMEOUT", 2))
    checks = {
        "database": {"ok": False, "error": None},
        "redis": {"ok": False, "error": None},
    }

    for name, fn in (("database", _check_database), ("redis", _check_redis)):
        try:
            checks[name] = _run_with_timeout(fn, timeout_seconds)
        except (
            Exception
        ) as exc:  # noqa: BLE001 — health endpoint must surface any dependency failure
            logger.warning("Readiness probe failed for %s: %s", name, exc)
            checks[name] = {
                "ok": False,
                "error": str(exc) if getattr(settings, "DEBUG", False) else "unavailable",
            }

    all_ok = all(check.get("ok") for check in checks.values())
    payload = {
        "ok": all_ok,
        "checks": checks,
        "host": request.get_host(),
    }
    return JsonResponse(payload, status=200 if all_ok else 503)


def sentry_test_error(request):
    """Deliberate error endpoint for verifying Sentry + Tempo correlation.

    Accessible only when DEBUG=True or when an authenticated superuser/staff user
    calls it; returns 404 otherwise so it cannot be abused in production.
    """
    user = getattr(request, "user", None)
    allowed = bool(getattr(settings, "DEBUG", False)) or bool(
        user
        and getattr(user, "is_authenticated", False)
        and (getattr(user, "is_superuser", False) or getattr(user, "is_staff", False))
    )
    if not allowed:
        return JsonResponse({"ok": False, "detail": "Not found."}, status=404)
    raise RuntimeError("SuperMart deliberate Sentry verification error")
