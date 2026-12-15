"""URL configuration for tenant schemas."""

from django.conf import settings
from django.urls import include, path, re_path
from django.views.static import serve

from config.dev_urls import dev_tooling_urlpatterns
from config.health import readiness_health, sentry_test_error, tenant_health

urlpatterns = [
    # No `admin.site.urls` here. The tenant schema mounted the Django admin at
    # /admin/, which applies none of the DRF permission classes and none of the
    # branch scoping — a tenant `is_staff` user could browse the raw
    # access_userrole table and read every branch assignment in the tenant,
    # bypassing scope_queryset_by_branch_access entirely. Platform operators keep
    # their admin on the public schema (config/public_urls.py).
    path("api/v1/health/tenant/", tenant_health, name="tenant-health"),
    path("api/v1/health/ready/", readiness_health, name="readiness-health"),
    path("api/v1/health/sentry-test/", sentry_test_error, name="sentry-test-error"),
    path(
        "api/v1/tenancy/",
        include(("apps.tenancy.urls.tenant", "tenancy"), namespace="tenancy-tenant"),
    ),
    path("api/v1/access/", include(("apps.access.urls", "access"), namespace="access")),
    path(
        "api/v1/billing/",
        include(("apps.billing.urls.tenant", "billing"), namespace="billing-tenant"),
    ),
    path(
        "api/v1/branches/",
        include(("apps.branch.urls.tenant", "branch"), namespace="branch"),
    ),
    path(
        "api/v1/hrm/",
        include(("apps.hrm.urls.tenant", "hrm"), namespace="hrm"),
    ),
    path(
        "api/v1/inventory/",
        include(("apps.inventory.urls.tenant", "inventory"), namespace="inventory"),
    ),
    path(
        "api/v1/pos/",
        include(("apps.inventory.urls.pos", "pos"), namespace="pos"),
    ),
    path(
        "api/v1/configuration/",
        include(
            ("apps.configuration.urls.tenant", "configuration"),
            namespace="configuration",
        ),
    ),
    path(
        "api/v1/ecommerce/",
        include(("apps.ecommerce.urls", "ecommerce"), namespace="ecommerce"),
    ),
    path(
        "api/v1/notifications/",
        include(("apps.notifications.urls", "notifications"), namespace="notifications"),
    ),
    path(
        "api/v1/integrations/",
        include(("apps.integrations.urls_tenant", "integrations"), namespace="integrations-tenant"),
    ),
]

urlpatterns += dev_tooling_urlpatterns()

urlpatterns += [
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
]
