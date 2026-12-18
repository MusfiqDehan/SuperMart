"""Platform System Health service backed by a fixed allowlist of PromQL queries."""

from __future__ import annotations

import json
import logging
import math
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

SYSTEM_HEALTH_CACHE_KEY = "platform:system_health:v1"
SYSTEM_HEALTH_CACHE_TTL = 30
PROMETHEUS_TIMEOUT_SECONDS = 2.0

# Fixed PromQL queries — never accept user-supplied expressions.
_SCALAR_QUERIES: dict[str, str] = {
    "uptime_percent": (
        '100 * avg(probe_success{job="blackbox-http"})'
    ),
    "requests_per_second": "supermart:http_requests:rate5m",
    "error_rate_percent": "100 * supermart:http_errors:ratio_rate5m",
    "p95_latency_ms": "1000 * supermart:http_request_duration:p95_5m",
    "pos_checkout_p95_ms": "1000 * supermart:pos_checkout_latency:p95_5m",
    "celery_queue_depth": "sum(celery_queue_length)",
    "celery_workers_online": "sum(celery_workers)",
    "db_connections_percent": (
        "100 * (sum(pg_stat_activity_count) / clamp_min(max(pg_settings_max_connections), 1))"
    ),
    "redis_memory_percent": (
        "100 * (redis_memory_used_bytes / clamp_min(redis_memory_max_bytes, 1))"
    ),
    "payment_success_ratio_24h_percent": (
        '100 * (sum(increase(supermart_payment_attempts_total{outcome="success"}[24h])) '
        '/ clamp_min(sum(increase(supermart_payment_attempts_total[24h])), 1))'
    ),
    "slo_error_budget_remaining_percent": (
        '100 * clamp_min(1 - ((sum(increase(supermart_tenant_requests_total{status_class="5xx"}[30d])) '
        '/ clamp_min(sum(increase(supermart_tenant_requests_total[30d])), 1)) / 0.005), 0)'
    ),
}

_TOP_TENANTS_ERROR_QUERY = (
    'topk(10, sum by (tenant) (rate(supermart_tenant_requests_total{status_class="5xx"}[15m])) '
    '/ clamp_min(sum by (tenant) (rate(supermart_tenant_requests_total[15m])), 0.001))'
)

_TOP_TENANTS_TRAFFIC_QUERY = (
    "topk(10, sum by (tenant) (rate(supermart_tenant_requests_total[15m])))"
)


def _query_prometheus(prom_url: str, expr: str, timeout: float = PROMETHEUS_TIMEOUT_SECONDS) -> list[dict[str, Any]]:
    query = urllib.parse.urlencode({"query": expr})
    url = f"{prom_url.rstrip('/')}/api/v1/query?{query}"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if payload.get("status") != "success":
        raise RuntimeError(payload.get("error") or "Prometheus query failed")
    return payload.get("data", {}).get("result", [])


def _extract_scalar(results: list[dict[str, Any]]) -> float | None:
    if not results:
        return None
    raw_value = results[0].get("value")
    if not isinstance(raw_value, list) or len(raw_value) < 2:
        return None
    try:
        parsed = float(raw_value[1])
    except (TypeError, ValueError):
        return None
    if math.isnan(parsed) or math.isinf(parsed):
        return None
    return round(parsed, 3)


def get_system_health_snapshot(*, bypass_cache: bool = False) -> dict[str, Any]:
    """Return cached platform health snapshot from Prometheus (degrades cleanly)."""
    if not bypass_cache:
        cached = cache.get(SYSTEM_HEALTH_CACHE_KEY)
        if cached is not None:
            return cached

    prom_url = getattr(settings, "PROMETHEUS_URL", "http://prometheus:9090").strip()
    grafana_url = getattr(
        settings, "GRAFANA_BASE_URL", "https://grafana.musfiqdehan.com"
    ).strip()

    metrics_data: dict[str, float | None] = {key: None for key in _SCALAR_QUERIES}
    top_tenants: list[dict[str, Any]] = []
    degraded = False
    degraded_reason = ""

    if not prom_url:
        degraded = True
        degraded_reason = "PROMETHEUS_URL is not configured."
    else:
        from concurrent.futures import ThreadPoolExecutor

        failed_count = 0

        def _fetch_scalar(item):
            k, expr = item
            try:
                return k, _extract_scalar(_query_prometheus(prom_url, expr)), None
            except (urllib.error.URLError, TimeoutError, OSError, RuntimeError, ValueError) as exc:
                return k, None, str(exc)

        with ThreadPoolExecutor(max_workers=6) as pool:
            for key, val, err in pool.map(_fetch_scalar, _SCALAR_QUERIES.items()):
                if err is not None:
                    failed_count += 1
                    if not degraded_reason:
                        degraded_reason = err
                else:
                    metrics_data[key] = val

        if failed_count == len(_SCALAR_QUERIES):
            degraded = True
        else:
            try:
                err_rows = _query_prometheus(prom_url, _TOP_TENANTS_ERROR_QUERY)
                rps_rows = _query_prometheus(prom_url, _TOP_TENANTS_TRAFFIC_QUERY)
                rps_by_tenant: dict[str, float] = {}
                for row in rps_rows:
                    t = str(row.get("metric", {}).get("tenant") or "unknown")
                    val = _extract_scalar([row])
                    if val is not None:
                        rps_by_tenant[t] = val

                for row in err_rows:
                    tenant_name = str(row.get("metric", {}).get("tenant") or "unknown")
                    err_ratio = _extract_scalar([row]) or 0.0
                    top_tenants.append(
                        {
                            "tenant": tenant_name,
                            "error_rate_percent": round(err_ratio * 100.0, 2),
                            "requests_per_second": round(rps_by_tenant.get(tenant_name, 0.0), 3),
                        }
                    )
                top_tenants.sort(
                    key=lambda item: (-item["error_rate_percent"], -item["requests_per_second"])
                )
            except (urllib.error.URLError, TimeoutError, OSError, RuntimeError, ValueError) as exc:
                logger.debug("Prometheus tenant breakdown failed: %s", exc)
                if failed_count > 0:
                    degraded = True

    snapshot: dict[str, Any] = {
        "degraded": degraded,
        "degraded_reason": degraded_reason if degraded else "",
        "grafana_url": grafana_url,
        "metrics": metrics_data,
        "top_tenants_by_errors": top_tenants,
        "cache_ttl_seconds": SYSTEM_HEALTH_CACHE_TTL,
    }
    cache.set(SYSTEM_HEALTH_CACHE_KEY, snapshot, SYSTEM_HEALTH_CACHE_TTL)
    return snapshot
