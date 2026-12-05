"""Timing middleware attaches duration headers on API responses."""

import pytest
from django.test import Client, override_settings


@pytest.mark.django_db
@override_settings(ROOT_URLCONF="config.public_urls")
def test_api_response_includes_timing_header():
    client = Client()
    response = client.get("/api/v1/health/ready/", HTTP_HOST="localhost")
    assert "X-Response-Time-Ms" in response.headers
    assert float(response.headers["X-Response-Time-Ms"]) >= 0
