"""Read-only Platform System Health endpoint backed by internal Prometheus."""

from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework.views import APIView

from apps.platform_owner.services.system_health import get_system_health_snapshot
from apps.tenancy.permissions import IsPlatformFeaturePermission
from shared.responses import success_response


class PlatformSystemHealthView(APIView):
    """Return fixed-query Prometheus health metrics for platform owners."""

    permission_classes = [
        IsPlatformFeaturePermission.require("platform.dashboard", "view")
    ]

    @extend_schema(
        summary="Get platform system health snapshot",
        description=(
            "Executes a fixed set of PromQL queries against internal Prometheus "
            "(cached 30s) and returns platform availability, latency, worker queue, "
            "datastore utilization, SLO error budget, and top tenants by error rate."
        ),
        tags=["Platform Operations"],
    )
    def get(self, request):
        bypass = (request.query_params.get("refresh") or "").strip().lower() in (
            "1",
            "true",
        )
        snapshot = get_system_health_snapshot(bypass_cache=bypass)
        return success_response(data=snapshot)
