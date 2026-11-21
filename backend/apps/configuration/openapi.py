"""drf-spectacular helpers for configuration API documentation."""

from shared.openapi import document_api_view, envelope_responses

CONFIGURATION_TENANT_TAG = "Configuration - Tenant"

__all__ = [
    "CONFIGURATION_TENANT_TAG",
    "document_api_view",
    "envelope_responses",
]
