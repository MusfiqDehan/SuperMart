from decimal import Decimal, InvalidOperation

from django.db.models import Sum
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, schema_context
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.billing.models import (
    TenantProductSubscription,
    TenantSubscriptionInvoice,
)
from apps.billing.openapi import (
    PUBLIC_BILLING_TAG,
    TENANT_BILLING_TAG,
    envelope_responses,
)
from apps.billing.serializers.subscription import (
    InitiateSubscriptionChangeSerializer,
    TenantProductSubscriptionSerializer,
)
from apps.billing.services.limits_sync import compute_effective_limits
from apps.billing.services.factory import get_gateway
from apps.billing.services.subscription_billing import (
    activate_tenant_subscription,
    initiate_for_tenant,
    list_platform_subscription_payment_methods,
    resolve_platform_gateway_credentials,
)
from apps.tenancy.models import PlatformSettings, Tenant
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.tenancy.helpers import is_tenant_admin_user


@extend_schema(
    tags=[TENANT_BILLING_TAG],
    summary="Get tenant subscription summary",
    description=(
        "Returns active subscriptions, effective plan limits, and payment totals for the "
        "current tenant. Only tenant administrators can access this endpoint."
    ),
    responses={
        status.HTTP_200_OK: OpenApiResponse(
            description="Subscription summary envelope."
        )
    },
)
class SubscriptionSummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not is_tenant_admin_user(request.user):
            return error_response(
                message="Only tenant administrators can view subscription summary.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        tenant = getattr(request, "tenant", None)
        if tenant is None:
            return error_response(
                message="Tenant context not found.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        with schema_context(get_public_schema_name()):
            live = Tenant.objects.filter(pk=tenant.pk).first()
            if live is None:
                return error_response(
                    message="Tenant not found.",
                    error_code=str(ErrorCode.TENANT_NOT_FOUND),
                    http_status=status.HTTP_404_NOT_FOUND,
                )
            ps = PlatformSettings.objects.first()
            currency = ps.default_currency if ps else "USD"
            subscriptions = TenantProductSubscription.objects.filter(
                tenant=live
            ).select_related("package", "software_product")
            total_paid = TenantSubscriptionInvoice.objects.filter(
                tenant=live,
                status=TenantSubscriptionInvoice.STATUS_SUCCESS,
            ).aggregate(total=Sum("amount"))["total"] or Decimal("0")
            limits = compute_effective_limits(live)
            payload = {
                "subscriptions": TenantProductSubscriptionSerializer(
                    subscriptions, many=True
                ).data,
                "effective_limits": {
                    "max_branches": limits.max_branches,
                    "max_users": limits.max_users,
                    "max_custom_roles": limits.max_custom_roles,
                    "max_admins": limits.max_admins,
                    "max_staff": limits.max_staff,
                    "per_role_limits": limits.per_role_limits,
                    "feature_keys": sorted(limits.feature_keys),
                },
                "total_paid": total_paid,
                "currency": currency,
                "status": live.status,
                "is_trial": live.is_trial,
                "available_payment_methods": list_platform_subscription_payment_methods(),
            }
        return success_response(data=payload, message="Subscription summary retrieved.")


@extend_schema(
    tags=[TENANT_BILLING_TAG],
    summary="Initiate tenant subscription change",
    description=(
        "Starts a subscription plan change for the current tenant and returns a payment "
        "gateway redirect URL plus invoice metadata. Only tenant administrators can "
        "access this endpoint."
    ),
    request=InitiateSubscriptionChangeSerializer,
    responses=envelope_responses(
        (status.HTTP_201_CREATED, "Subscription change initiated."),
        (status.HTTP_400_BAD_REQUEST, "Validation error."),
        (status.HTTP_403_FORBIDDEN, "Permission denied."),
        (status.HTTP_503_SERVICE_UNAVAILABLE, "Payment gateway unavailable."),
    ),
)
class InitiateSubscriptionChangeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not is_tenant_admin_user(request.user):
            return error_response(
                message="Only tenant administrators can change subscription plans.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        tenant = getattr(request, "tenant", None)
        if tenant is None:
            return error_response(
                message="Tenant context not found.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = InitiateSubscriptionChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            gateway_url, tran_id, invoice = initiate_for_tenant(
                tenant=tenant,
                package_slug=data["package_slug"],
                billing_cycle=data["billing_cycle"],
                request=request,
                software_product_slug=data.get("software_product_slug") or None,
                coupon_code=data.get("coupon_code") or "",
                gateway_slug=data.get("gateway_slug") or "",
                bkash_sender_number=data.get("bkash_sender_number") or "",
                bkash_trx_id=data.get("bkash_trx_id") or "",
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        except RuntimeError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.PAYMENT_FAILED),
                http_status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return success_response(
            data={
                "gateway_url": gateway_url,
                "tran_id": tran_id,
                "invoice_id": str(invoice.id),
                "status": invoice.status,
                "gateway_slug": invoice.gateway_slug,
            },
            message=(
                "Manual bKash payment submitted for verification."
                if invoice.gateway_slug == "bkash_personal"
                else "Subscription change initiated."
            ),
            http_status=status.HTTP_201_CREATED,
        )


class _SubscriptionCallbackView(APIView):
    permission_classes = [AllowAny]
    final_status = TenantSubscriptionInvoice.STATUS_FAILED

    @staticmethod
    def _get_param(request, key: str) -> str:
        data_value = request.data.get(key) if isinstance(request.data, dict) else None
        post_value = request.POST.get(key)
        query_value = request.query_params.get(key)
        return str(data_value or post_value or query_value or "").strip()

    def _validate_with_gateway(
        self, invoice: TenantSubscriptionInvoice, val_id: str
    ) -> tuple[dict | None, str]:
        """Validate a completed payment with the gateway.

        Returns ``(validation_result, "")`` on success or ``(None, error_message)``
        when the payment could not be verified server-side.
        """
        if not invoice.gateway_slug:
            return None, "Invoice has no payment gateway configured."
        resolved = resolve_platform_gateway_credentials(
            invoice.gateway_slug, require_subscription_enabled=False
        )
        if resolved is None:
            return None, "Payment gateway is not configured."
        creds, is_sandbox = resolved
        try:
            service = get_gateway(
                invoice.gateway_slug,
                credentials=creds,
                is_sandbox=is_sandbox,
                success_url="",
                fail_url="",
                cancel_url="",
                ipn_url="",
            )
            result = service.validate(val_id)
        except ValueError as exc:
            return None, f"Payment validation request failed: {exc}"
        status_text = str(result.get("status", "")).upper()
        if status_text not in {"VALID", "VALIDATED"}:
            return None, "Payment could not be validated with the gateway."
        validated_tran_id = str(result.get("tran_id", "")).strip()
        if validated_tran_id and validated_tran_id != invoice.tran_id:
            return None, "Validated transaction ID does not match the invoice."
        if not validated_tran_id:
            return None, "Gateway validation did not return a matching tran_id."
        try:
            paid_amount = Decimal(str(result.get("amount", "")))
        except (InvalidOperation, TypeError):
            return None, "Gateway validation returned an invalid amount."
        if abs(paid_amount - invoice.amount) > Decimal("0.01"):
            return None, "Validated payment amount does not match the invoice."
        paid_currency = str(result.get("currency", invoice.currency)).upper()
        if paid_currency != invoice.currency.upper():
            return None, "Validated payment currency does not match the invoice."
        return result, ""

    def _process(self, request, tran_id: str | None = None):
        tran_id = tran_id or self._get_param(request, "tran_id")
        if not tran_id:
            return error_response(
                message="tran_id is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        from django.db import transaction

        with schema_context(get_public_schema_name()), transaction.atomic():
            invoice = (
                TenantSubscriptionInvoice.objects.select_for_update()
                .filter(tran_id=tran_id)
                .first()
            )
            if invoice is None:
                return error_response(
                    message="Invoice not found.",
                    error_code=str(ErrorCode.NOT_FOUND),
                    http_status=status.HTTP_404_NOT_FOUND,
                )
            if invoice.status == TenantSubscriptionInvoice.STATUS_SUCCESS:
                return success_response(
                    data={"tran_id": tran_id, "status": invoice.status},
                    message="Already processed.",
                )

            validation_result = None
            val_id = ""
            if self.final_status == TenantSubscriptionInvoice.STATUS_SUCCESS:
                val_id = self._get_param(request, "val_id")
                if not val_id:
                    return error_response(
                        message="val_id is required for successful payments.",
                        error_code=str(ErrorCode.VALIDATION_ERROR),
                        http_status=status.HTTP_400_BAD_REQUEST,
                    )
                if (
                    TenantSubscriptionInvoice.objects.filter(val_id=val_id)
                    .exclude(pk=invoice.pk)
                    .exists()
                ):
                    return error_response(
                        message="Payment validation ID has already been redeemed.",
                        error_code=str(ErrorCode.PAYMENT_FAILED),
                        http_status=status.HTTP_400_BAD_REQUEST,
                    )
                validation_result, validation_error = self._validate_with_gateway(
                    invoice, val_id
                )
                if validation_error:
                    return error_response(
                        message=validation_error,
                        error_code=str(ErrorCode.PAYMENT_FAILED),
                        http_status=status.HTTP_400_BAD_REQUEST,
                    )

            invoice.status = self.final_status
            if validation_result is not None:
                invoice.val_id = val_id
                invoice.validated_at = timezone.now()
                invoice.gateway_response = {
                    **(invoice.gateway_response or {}),
                    "val_id": val_id,
                    "validation": validation_result,
                }
                invoice.save(
                    update_fields=[
                        "status",
                        "val_id",
                        "validated_at",
                        "gateway_response",
                        "updated_at",
                    ]
                )
            else:
                invoice.save(update_fields=["status", "updated_at"])
            if self.final_status == TenantSubscriptionInvoice.STATUS_SUCCESS:
                activate_tenant_subscription(invoice)
            from shared.observability.metrics import record_payment_attempt

            outcome_map = {
                TenantSubscriptionInvoice.STATUS_SUCCESS: "success",
                TenantSubscriptionInvoice.STATUS_CANCELLED: "cancelled",
            }
            record_payment_attempt(
                gateway=invoice.gateway_slug or "other",
                outcome=outcome_map.get(self.final_status, "failure"),
            )
        return success_response(
            data={"tran_id": tran_id, "status": self.final_status},
            message="Payment callback processed.",
        )


@extend_schema(
    tags=[PUBLIC_BILLING_TAG],
    summary="Process subscription payment IPN callback",
    description=(
        "Receives instant payment notification callbacks from the payment gateway on "
        "the public schema. No authentication is required; gateway validation is handled "
        "server-side."
    ),
    request={
        "application/x-www-form-urlencoded": {
            "type": "object",
            "properties": {
                "tran_id": {"type": "string"},
                "val_id": {"type": "string"},
                "status": {"type": "string"},
            },
        }
    },
    responses=envelope_responses(
        (status.HTTP_200_OK, "Payment callback processed."),
        (status.HTTP_400_BAD_REQUEST, "Validation error."),
        (status.HTTP_404_NOT_FOUND, "Invoice not found."),
    ),
    auth=[],
)
class SubscriptionIPNView(_SubscriptionCallbackView):
    def post(self, request):
        tran_id = request.data.get("tran_id") or request.POST.get("tran_id")
        val_id = request.data.get("val_id") or request.POST.get("val_id")
        status_text = (
            request.data.get("status") or request.POST.get("status") or ""
        ).upper()

        if status_text == "VALID":
            if not val_id:
                return error_response(
                    message="val_id is required for successful payments.",
                    error_code=str(ErrorCode.VALIDATION_ERROR),
                    http_status=status.HTTP_400_BAD_REQUEST,
                )
            self.final_status = TenantSubscriptionInvoice.STATUS_SUCCESS
        elif status_text in {"FAILED", "CANCELLED"}:
            self.final_status = TenantSubscriptionInvoice.STATUS_FAILED
        else:
            self.final_status = TenantSubscriptionInvoice.STATUS_PENDING
        return self._process(request, tran_id=tran_id)


class _SubscriptionBrowserCallbackView(_SubscriptionCallbackView):
    authentication_classes = []
    redirect_status = "failed"

    @staticmethod
    def _wants_browser_redirect(request) -> bool:
        accept = (request.META.get("HTTP_ACCEPT") or "").lower()
        return "text/html" in accept and "application/json" not in accept.split(",")[0]

    @staticmethod
    def _tenant_billing_redirect_url(tran_id: str, outcome: str) -> str:
        from urllib.parse import urlencode
        from django.conf import settings as dj_settings
        from apps.tenancy.models import Domain

        scheme = getattr(dj_settings, "TENANT_FRONTEND_SCHEME", "http") or "http"
        port = str(getattr(dj_settings, "TENANT_FRONTEND_PORT", "") or "").strip()
        base = getattr(dj_settings, "FRONTEND_BASE_URL", "http://localhost:3002").rstrip("/")
        with schema_context(get_public_schema_name()):
            inv = (
                TenantSubscriptionInvoice.objects.filter(tran_id=tran_id)
                .select_related("tenant")
                .first()
            )
            if inv and inv.tenant:
                dom = (
                    Domain.objects.filter(tenant=inv.tenant)
                    .order_by("-is_primary", "id")
                    .first()
                )
                if dom:
                    host = dom.domain
                    if port and port not in ("80", "443") and ":" not in host:
                        host = f"{host}:{port}"
                    base = f"{scheme}://{host}"
        qs = urlencode({"payment": outcome, "tran_id": tran_id})
        return f"{base}/dashboard/subscription?{qs}"

    def _handle_callback(self, request):
        from django.http import HttpResponseRedirect

        tran_id = self._get_param(request, "tran_id")
        resp = self._process(request)
        if self._wants_browser_redirect(request):
            outcome = (
                self.redirect_status
                if resp.status_code < 400
                else "failed"
            )
            url = self._tenant_billing_redirect_url(tran_id, outcome)
            redirect = HttpResponseRedirect(url)
            redirect.status_code = 303
            return redirect
        return resp

    def get(self, request):
        return self._handle_callback(request)

    def post(self, request):
        return self._handle_callback(request)


@extend_schema(
    tags=[PUBLIC_BILLING_TAG],
    summary="Handle successful subscription payment redirect",
    description=(
        "Browser redirect handler for successful subscription payments on the public "
        "schema. Accepts GET or POST from payment gateways and activates the subscription."
    ),
    responses=envelope_responses(
        (status.HTTP_200_OK, "Payment callback processed."),
        (status.HTTP_400_BAD_REQUEST, "Validation error."),
        (status.HTTP_404_NOT_FOUND, "Invoice not found."),
    ),
    auth=[],
)
class SubscriptionSuccessView(_SubscriptionBrowserCallbackView):
    final_status = TenantSubscriptionInvoice.STATUS_SUCCESS
    redirect_status = "success"


@extend_schema(
    tags=[PUBLIC_BILLING_TAG],
    summary="Handle failed subscription payment redirect",
    description=(
        "Browser redirect handler for failed subscription payments on the public schema. "
        "Accepts GET or POST and marks the invoice as failed."
    ),
    responses=envelope_responses(
        (status.HTTP_200_OK, "Payment callback processed."),
        (status.HTTP_400_BAD_REQUEST, "Validation error."),
        (status.HTTP_404_NOT_FOUND, "Invoice not found."),
    ),
    auth=[],
)
class SubscriptionFailView(_SubscriptionBrowserCallbackView):
    final_status = TenantSubscriptionInvoice.STATUS_FAILED
    redirect_status = "failed"


@extend_schema(
    tags=[PUBLIC_BILLING_TAG],
    summary="Handle cancelled subscription payment redirect",
    description=(
        "Browser redirect handler for cancelled subscription payments on the public "
        "schema. Accepts GET or POST and marks the invoice as cancelled."
    ),
    responses=envelope_responses(
        (status.HTTP_200_OK, "Payment callback processed."),
        (status.HTTP_400_BAD_REQUEST, "Validation error."),
        (status.HTTP_404_NOT_FOUND, "Invoice not found."),
    ),
    auth=[],
)
class SubscriptionCancelView(_SubscriptionBrowserCallbackView):
    final_status = TenantSubscriptionInvoice.STATUS_CANCELLED
    redirect_status = "cancelled"
