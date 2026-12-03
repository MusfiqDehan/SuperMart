"""Ensure tenant-scoped API routes are registered on the public URLconf."""

from django.urls import resolve

TENANT_ROUTE_CHECKS = (
    ("/api/v1/inventory/brands/", "brand-list"),
    ("/api/v1/inventory/categories/", "category-list"),
    ("/api/v1/pos/products/", "pos-product-list"),
    ("/api/v1/configuration/pos/checkout/receipt/", "pos-checkout-receipt-config"),
    ("/api/v1/branches/", "branch-list"),
    ("/api/v1/access/roles/", "role-list"),
)


def test_public_urlconf_includes_tenant_scoped_api_routes():
    for path, url_name in TENANT_ROUTE_CHECKS:
        match = resolve(path, urlconf="config.public_urls")
        assert match.url_name == url_name, path
