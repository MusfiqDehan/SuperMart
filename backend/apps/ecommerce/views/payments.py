from rest_framework.permissions import AllowAny
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.ecommerce.services.payments import handle_gateway_callback
from shared.responses import success_response


def _payload(request) -> dict:
    data = {}
    data.update(request.query_params.dict())
    if hasattr(request, "data") and isinstance(request.data, dict):
        data.update(request.data)
    return data


class EcommercePaymentCallbackView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_checkout"
    authentication_classes = []

    outcome = "success"

    def get(self, request):
        return self._handle(request)

    def post(self, request):
        return self._handle(request)

    def _handle(self, request):
        from urllib.parse import urlencode
        from django.conf import settings as dj_settings
        from django.http import HttpResponseRedirect
        from django_tenants.utils import get_public_schema_name, schema_context
        from apps.ecommerce.services.payments import parse_tran_id
        from apps.ecommerce.services.tracking import order_tracking_path
        from apps.tenancy.models import Domain

        payload = _payload(request)
        tran_id = str(payload.get("tran_id") or "")
        order, verified = handle_gateway_callback(
            tran_id=tran_id, payload=payload, outcome=self.outcome
        )

        accept = (request.META.get("HTTP_ACCEPT") or "").lower()
        wants_redirect = (
            self.outcome in {"success", "fail", "cancel"}
            and not isinstance(self, EcommercePaymentIPNView)
            and "text/html" in accept
            and "application/json" not in accept.split(",")[0]
        )
        if wants_redirect and order is not None:
            schema_name, _ = parse_tran_id(tran_id)
            scheme = getattr(dj_settings, "TENANT_FRONTEND_SCHEME", "http") or "http"
            port = str(getattr(dj_settings, "TENANT_FRONTEND_PORT", "") or "").strip()
            base = getattr(dj_settings, "FRONTEND_BASE_URL", "http://localhost:3002").rstrip("/")
            with schema_context(get_public_schema_name()):
                dom = (
                    Domain.objects.filter(tenant__schema_name=schema_name)
                    .exclude(is_custom=True, is_verified=False)
                    .order_by("-is_primary", "id")
                    .first()
                )
                if dom:
                    host = dom.domain
                    if port and port not in ("80", "443") and ":" not in host:
                        host = f"{host}:{port}"
                    base = f"{scheme}://{host}"
            if verified:
                tracking = order_tracking_path(order)
                sep = "&" if "?" in tracking else "?"
                url = f"{base}{tracking}{sep}{urlencode({'payment': 'success'})}"
            else:
                effective_outcome = "failed" if self.outcome == "success" else self.outcome
                url = f"{base}/store/order?{urlencode({'payment': effective_outcome})}"
            resp = HttpResponseRedirect(url)
            resp.status_code = 303
            return resp

        return success_response(
            data={
                "tran_id": tran_id,
                "status": getattr(order, "status", self.outcome),
                "verified": verified,
                "order_id": str(order.id) if (order and verified) else "",
            }
        )


class EcommercePaymentSuccessView(EcommercePaymentCallbackView):
    outcome = "success"


class EcommercePaymentFailView(EcommercePaymentCallbackView):
    outcome = "fail"


class EcommercePaymentCancelView(EcommercePaymentCallbackView):
    outcome = "cancel"


class EcommercePaymentIPNView(EcommercePaymentCallbackView):
    outcome = "success"
