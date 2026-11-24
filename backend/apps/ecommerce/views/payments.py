from rest_framework import status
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
        payload = _payload(request)
        tran_id = str(payload.get("tran_id") or "")
        order = handle_gateway_callback(
            tran_id=tran_id, payload=payload, outcome=self.outcome
        )
        return success_response(
            data={
                "tran_id": tran_id,
                "status": getattr(order, "status", self.outcome),
                "order_id": str(order.id) if order else "",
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
