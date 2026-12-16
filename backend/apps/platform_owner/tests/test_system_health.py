"""Tests for GET /api/v1/platform-owner/system-health/ endpoint."""

from __future__ import annotations

import urllib.error
from unittest import mock

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.platform_owner.services import system_health as sh_service


def _auth_client(platform_superadmin) -> APIClient:
    client = APIClient()
    login = client.post(
        "/api/v1/platform-owner/auth/login/",
        {"email": "platform@test.com", "password": "TestPass1!"},
        format="json",
        HTTP_HOST="localhost",
    )
    assert login.status_code == 200
    token = login.data["data"]["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


@pytest.mark.django_db
def test_system_health_requires_platform_auth(public_schema):
    client = APIClient()
    resp = client.get("/api/v1/platform-owner/system-health/", HTTP_HOST="localhost")
    assert resp.status_code in (401, 403)


@pytest.mark.django_db
def test_system_health_returns_metrics_and_caches(public_schema, platform_superadmin):
    cache.delete(sh_service.SYSTEM_HEALTH_CACHE_KEY)
    client = _auth_client(platform_superadmin)

    def _fake_query(_url: str, expr: str, timeout: float = 2.0):
        if "topk(10" in expr and "5xx" in expr:
            return [{"metric": {"tenant": "demo"}, "value": [1700000000, "0.015"]}]
        if "topk(10" in expr:
            return [{"metric": {"tenant": "demo"}, "value": [1700000000, "4.2"]}]
        return [{"metric": {}, "value": [1700000000, "99.8"]}]

    with mock.patch.object(sh_service, "_query_prometheus", side_effect=_fake_query) as m:
        resp1 = client.get("/api/v1/platform-owner/system-health/", HTTP_HOST="localhost")
        assert resp1.status_code == 200
        data = resp1.data["data"]
        assert data["degraded"] is False
        assert data["metrics"]["uptime_percent"] == 99.8
        assert data["top_tenants_by_errors"][0]["tenant"] == "demo"
        assert data["top_tenants_by_errors"][0]["error_rate_percent"] == 1.5
        calls_after_first = m.call_count

        # Second call hits 30s cache — no additional Prometheus calls.
        resp2 = client.get("/api/v1/platform-owner/system-health/", HTTP_HOST="localhost")
        assert resp2.status_code == 200
        assert m.call_count == calls_after_first


@pytest.mark.django_db
def test_system_health_degrades_gracefully_when_prometheus_down(
    public_schema, platform_superadmin
):
    cache.delete(sh_service.SYSTEM_HEALTH_CACHE_KEY)
    client = _auth_client(platform_superadmin)

    with mock.patch.object(
        sh_service,
        "_query_prometheus",
        side_effect=urllib.error.URLError("connection refused"),
    ):
        resp = client.get("/api/v1/platform-owner/system-health/", HTTP_HOST="localhost")
    assert resp.status_code == 200
    data = resp.data["data"]
    assert data["degraded"] is True
    assert "connection refused" in data["degraded_reason"]
    # success_response strips None values recursively (per AGENTS.md).
    assert data.get("metrics", {}).get("uptime_percent") is None
