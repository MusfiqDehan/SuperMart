"""Public OAuth endpoints, bKash Merchant callback, and SteadFast/Pathao webhooks."""

from __future__ import annotations

import json
import urllib.parse

from django.conf import settings
from django.http import HttpResponseRedirect
from django.utils import timezone
from django_tenants.utils import get_public_schema_name, schema_context
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.billing.models import PaymentTransaction, TenantSubscriptionInvoice
from apps.billing.services.subscription_billing import activate_tenant_subscription
from apps.ecommerce.auth import create_customer_session, set_customer_session_cookie
from apps.ecommerce.models import CustomerAccount, EcommerceOrder
from apps.ecommerce.services.checkout import confirm_paid_order, release_order_stock
from apps.integrations.models import PlatformIntegrationConfig, TenantIntegrationConfig
from apps.integrations.registry import SLUG_BKASH_MERCHANT, SLUG_STRIPE
from apps.integrations.services.bkash_merchant import BkashMerchantService
from apps.integrations.services.google_oauth import (
    PORTAL_PLATFORM,
    PORTAL_STOREFRONT,
    PORTAL_TENANT_STAFF,
    build_google_authorize_url,
    complete_google_callback,
    consume_google_handoff,
)
from apps.integrations.services.pathao import process_pathao_webhook
from apps.integrations.services.steadfast import process_steadfast_webhook
from apps.integrations.services.stripe_service import (
    StripeService,
    verify_stripe_webhook_signature,
)
from rest_framework_simplejwt.tokens import RefreshToken

from apps.platform_owner.services.auth import PlatformAuthService
from apps.tenancy.models import Tenant, User
from shared.auth import set_auth_cookies, set_platform_auth_cookies
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode


class GoogleOAuthStartView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "integrations_oauth"

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Initiate Google OAuth 2.0 PKCE redirect for storefront, staff, or platform login",
    )
    def get(self, request):
        portal = (request.query_params.get("portal") or PORTAL_STOREFRONT).strip()
        next_path = (request.query_params.get("next") or "").strip()
        tenant = getattr(request, "tenant", None)
        if tenant is not None and tenant.schema_name == get_public_schema_name():
            tenant = None
        try:
            auth_url = build_google_authorize_url(
                request=request,
                portal=portal,
                tenant=tenant,
                next_path=next_path,
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        return HttpResponseRedirect(auth_url)


class GoogleOAuthCallbackView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "integrations_oauth"

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Handle Google OAuth 2.0 callback and redirect with single-use handoff code",
    )
    def get(self, request):
        err = (request.query_params.get("error") or "").strip()
        code = (request.query_params.get("code") or "").strip()
        state = (request.query_params.get("state") or "").strip()
        fallback_login = "/login"
        if err or not code or not state:
            msg = urllib.parse.quote(err or "google_auth_cancelled")
            return HttpResponseRedirect(f"{fallback_login}?error={msg}")
        try:
            result = complete_google_callback(code=code, state=state)
        except Exception as exc:
            msg = urllib.parse.quote(str(exc)[:180])
            return HttpResponseRedirect(f"{fallback_login}?error={msg}")
        return HttpResponseRedirect(result["redirect_url"])


class GoogleOAuthHandoffExchangeView(APIView):
    """Server-to-server handoff exchange called by Next.js /auth-handoff."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "integrations_oauth"

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Exchange a single-use Google OAuth handoff code for HttpOnly cookies",
    )
    def post(self, request):
        code = str((request.data or {}).get("code") or "").strip()
        payload = consume_google_handoff(code)
        if not payload:
            return error_response(
                message="Invalid or expired Google login handoff code.",
                error_code=str(ErrorCode.INVALID_CREDENTIALS),
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        portal = payload.get("portal")
        target_schema = payload.get("tenant_schema") or get_public_schema_name()

        if portal == PORTAL_PLATFORM:
            with schema_context(get_public_schema_name()):
                user = User.objects.filter(
                    id=payload.get("user_id"), is_active=True
                ).first()
                if user is None:
                    return error_response(
                        message="Platform user not found.",
                        error_code=str(ErrorCode.INVALID_CREDENTIALS),
                        http_status=status.HTTP_401_UNAUTHORIZED,
                    )
                user.last_login = timezone.now()
                user.save(update_fields=["last_login", "updated_at"])
                access, refresh = PlatformAuthService._issue_tokens(user)
                response = success_response(
                    data={"portal": PORTAL_PLATFORM, "email": user.email},
                    message="Signed in with Google.",
                )
                set_platform_auth_cookies(response, access=access, refresh=refresh)
                return response

        if portal == PORTAL_TENANT_STAFF:
            with schema_context(get_public_schema_name()):
                tenant_obj = Tenant.objects.filter(schema_name=target_schema).first()
            with schema_context(target_schema):
                user = User.objects.filter(
                    id=payload.get("user_id"), is_active=True
                ).first()
                if user is None:
                    return error_response(
                        message="Tenant user not found.",
                        error_code=str(ErrorCode.INVALID_CREDENTIALS),
                        http_status=status.HTTP_401_UNAUTHORIZED,
                    )
                user.last_login = timezone.now()
                user.save(update_fields=["last_login", "updated_at"])
                refresh = RefreshToken.for_user(user)
                refresh["tenant_schema"] = target_schema
                refresh["tenant_name"] = tenant_obj.name if tenant_obj else target_schema
                refresh["tenant_domain"] = request.get_host().split(":", 1)[0]
                access = refresh.access_token
                access["tenant_schema"] = target_schema
                response = success_response(
                    data={"portal": PORTAL_TENANT_STAFF, "email": user.email},
                    message="Signed in with Google.",
                )
                set_auth_cookies(response, access=str(access), refresh=str(refresh))
                return response

        if portal == PORTAL_STOREFRONT:
            with schema_context(target_schema):
                account = CustomerAccount.objects.filter(
                    id=payload.get("account_id"), is_active=True
                ).first()
                if account is None:
                    return error_response(
                        message="Customer account not found.",
                        error_code=str(ErrorCode.INVALID_CREDENTIALS),
                        http_status=status.HTTP_401_UNAUTHORIZED,
                    )
                raw = create_customer_session(account, request)
                response = success_response(
                    data={"portal": PORTAL_STOREFRONT, "email": account.email},
                    message="Signed in with Google.",
                )
                set_customer_session_cookie(response, raw, max_age=14 * 24 * 3600)
                return response

        return error_response(
            message="Unsupported OAuth portal.",
            error_code=str(ErrorCode.VALIDATION_ERROR),
            http_status=status.HTTP_400_BAD_REQUEST,
        )


def _tenant_subscription_redirect_url(tran_id: str, outcome: str) -> str:
    from apps.tenancy.models import Domain

    scheme = getattr(settings, "TENANT_FRONTEND_SCHEME", "http") or "http"
    port = str(getattr(settings, "TENANT_FRONTEND_PORT", "") or "").strip()
    base = (
        getattr(settings, "PUBLIC_FRONTEND_URL", "").strip()
        or getattr(settings, "FRONTEND_BASE_URL", "http://localhost:3002").strip()
    ).rstrip("/")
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
    qs = urllib.parse.urlencode({"payment": outcome, "tran_id": tran_id})
    return f"{base}/dashboard/subscription?{qs}"


class BkashMerchantCallbackView(APIView):
    """Handle bKash Merchant Tokenized Checkout redirect callback for storefront & SaaS billing."""

    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Execute & finalize a bKash Merchant Tokenized Checkout callback",
    )
    def get(self, request):
        payment_id = (request.query_params.get("paymentID") or "").strip()
        cb_status = (request.query_params.get("status") or "").strip().lower()
        scope = (request.query_params.get("scope") or "storefront").strip().lower()
        tran_id = (request.query_params.get("tran_id") or "").strip()
        schema_name = (request.query_params.get("schema") or "").strip()

        if scope == "subscription":
            return self._handle_subscription_callback(
                payment_id=payment_id, cb_status=cb_status, tran_id=tran_id
            )
        return self._handle_storefront_callback(
            request=request,
            payment_id=payment_id,
            cb_status=cb_status,
            tran_id=tran_id,
            schema_name=schema_name,
        )

    def _handle_subscription_callback(
        self, *, payment_id: str, cb_status: str, tran_id: str
    ):
        from decimal import Decimal, InvalidOperation
        from django.db import transaction

        if cb_status != "success" or not payment_id or not tran_id:
            return HttpResponseRedirect(
                _tenant_subscription_redirect_url(tran_id, cb_status or "failed")
            )

        with schema_context(get_public_schema_name()):
            pcfg = PlatformIntegrationConfig.objects.filter(
                slug=SLUG_BKASH_MERCHANT
            ).first()
            if pcfg is None:
                return HttpResponseRedirect(
                    _tenant_subscription_redirect_url(tran_id, "failed")
                )
            pub = pcfg.public_config or {}
            sec = pcfg.get_secrets()
            svc = BkashMerchantService(
                app_key=str(pub.get("app_key", "")),
                app_secret=sec.get("app_secret", ""),
                username=str(pub.get("username", "")),
                password=sec.get("password", ""),
                is_sandbox=pcfg.is_sandbox,
                cache_scope="platform",
            )
            exec_data = svc.execute_payment(payment_id)

        with schema_context(get_public_schema_name()), transaction.atomic():
            invoice = (
                TenantSubscriptionInvoice.objects.select_for_update()
                .filter(tran_id=tran_id)
                .first()
            )
            if invoice is None:
                return HttpResponseRedirect(
                    _tenant_subscription_redirect_url(tran_id, "failed")
                )
            if invoice.status == TenantSubscriptionInvoice.STATUS_SUCCESS:
                return HttpResponseRedirect(
                    _tenant_subscription_redirect_url(tran_id, "success")
                )

            trx_id = str(exec_data.get("trxID") or payment_id).strip()
            merchant_inv = str(exec_data.get("merchantInvoiceNumber") or "").strip()
            exec_currency = str(exec_data.get("currency") or "").strip().upper()
            try:
                exec_amount = Decimal(str(exec_data.get("amount", "")))
            except (InvalidOperation, TypeError):
                exec_amount = None

            amount_ok = (
                exec_amount is not None
                and abs(exec_amount - invoice.amount) <= Decimal("0.01")
            )
            currency_ok = not exec_currency or exec_currency == invoice.currency.upper()
            already_used = bool(
                trx_id
                and TenantSubscriptionInvoice.objects.filter(val_id=trx_id)
                .exclude(pk=invoice.pk)
                .exists()
            )

            if (
                str(exec_data.get("transactionStatus") or "").lower() == "completed"
                and merchant_inv == invoice.tran_id
                and amount_ok
                and currency_ok
                and not already_used
            ):
                invoice.status = TenantSubscriptionInvoice.STATUS_SUCCESS
                invoice.val_id = trx_id or None
                invoice.validated_at = timezone.now()
                invoice.gateway_response = {
                    **(invoice.gateway_response or {}),
                    "trx_id": trx_id,
                    "execution": exec_data,
                }
                invoice.save()
                activate_tenant_subscription(invoice)
                return HttpResponseRedirect(
                    _tenant_subscription_redirect_url(tran_id, "success")
                )
            return HttpResponseRedirect(
                _tenant_subscription_redirect_url(tran_id, "failed")
            )

    def _handle_storefront_callback(
        self, *, request, payment_id: str, cb_status: str, tran_id: str, schema_name: str
    ):
        from decimal import Decimal, InvalidOperation
        from django.db import transaction
        from apps.tenancy.models import Tenant

        target_schema = schema_name or getattr(getattr(request, "tenant", None), "schema_name", "")
        if not target_schema or target_schema == get_public_schema_name():
            return HttpResponseRedirect("/store/order?payment=failed")

        with schema_context(get_public_schema_name()):
            if not Tenant.objects.filter(schema_name=target_schema).exists():
                return HttpResponseRedirect("/store/order?payment=failed")

        if cb_status != "success" or not payment_id or not tran_id:
            return HttpResponseRedirect(f"/store/order?payment={cb_status or 'failed'}")

        with schema_context(target_schema):
            tcfg = TenantIntegrationConfig.objects.filter(
                slug=SLUG_BKASH_MERCHANT
            ).first()
            if tcfg is None:
                return HttpResponseRedirect("/store/order?payment=failed")
            pub = tcfg.public_config or {}
            sec = tcfg.get_secrets()
            svc = BkashMerchantService(
                app_key=str(pub.get("app_key", "")),
                app_secret=sec.get("app_secret", ""),
                username=str(pub.get("username", "")),
                password=sec.get("password", ""),
                is_sandbox=tcfg.is_sandbox,
                cache_scope=target_schema,
            )
            exec_data = svc.execute_payment(payment_id)

        with schema_context(target_schema), transaction.atomic():
            txn = (
                PaymentTransaction.objects.select_for_update()
                .filter(tran_id=tran_id, source_type="ecommerce_order")
                .first()
            )
            if txn is None:
                return HttpResponseRedirect("/store/order?payment=failed")
            order = (
                EcommerceOrder.objects.select_for_update()
                .filter(id=txn.source_id)
                .first()
            )
            if order is None:
                return HttpResponseRedirect("/store/order?payment=failed")

            order_num = urllib.parse.quote(order.order_number)
            if txn.status == PaymentTransaction.STATUS_SUCCESS:
                return HttpResponseRedirect(
                    f"/store/order?order={order_num}&payment=success"
                )

            trx_id = str(exec_data.get("trxID") or payment_id).strip()
            merchant_inv = str(exec_data.get("merchantInvoiceNumber") or "").strip()
            exec_currency = str(exec_data.get("currency") or "").strip().upper()
            try:
                exec_amount = Decimal(str(exec_data.get("amount", "")))
            except (InvalidOperation, TypeError):
                exec_amount = None

            amount_ok = (
                exec_amount is not None
                and abs(exec_amount - Decimal(order.grand_total)) <= Decimal("0.01")
            )
            currency_ok = not exec_currency or exec_currency == order.currency.upper()
            already_used = bool(
                trx_id
                and PaymentTransaction.objects.filter(val_id=trx_id)
                .exclude(pk=txn.pk)
                .exists()
            )

            if (
                str(exec_data.get("transactionStatus") or "").lower() == "completed"
                and merchant_inv == txn.tran_id
                and amount_ok
                and currency_ok
                and not already_used
            ):
                txn.status = PaymentTransaction.STATUS_SUCCESS
                txn.val_id = trx_id
                txn.validated_at = timezone.now()
                txn.gateway_response = exec_data
                txn.save()
                confirm_paid_order(order)
                return HttpResponseRedirect(
                    f"/store/order?order={order_num}&payment=success"
                )
            return HttpResponseRedirect(f"/store/order?order={order_num}&payment=failed")


class SteadFastWebhookView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "integrations_webhook"

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Receive SteadFast Courier delivery status webhook",
    )
    def post(self, request, tenant_slug: str, token: str):
        with schema_context(get_public_schema_name()):
            tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        payload = request.data if isinstance(request.data, dict) else {}
        ok = process_steadfast_webhook(tenant=tenant, token=token, payload=payload)
        if not ok:
            return error_response(
                message="Invalid webhook token.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        return success_response(data={"received": True}, message="Webhook processed.")


class PathaoWebhookView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "integrations_webhook"

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Receive Pathao Courier delivery status webhook",
    )
    def post(self, request, tenant_slug: str):
        with schema_context(get_public_schema_name()):
            tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        raw_body = request.body or b""
        try:
            payload = request.data if isinstance(request.data, dict) else json.loads(raw_body.decode("utf-8"))
        except Exception:
            payload = {}
        signature = (
            request.headers.get("X-PATHAO-Signature")
            or request.headers.get("X-Pathao-Signature")
            or ""
        )
        ok, secret = process_pathao_webhook(
            tenant=tenant, signature=signature, raw_body=raw_body, payload=payload
        )
        if not ok:
            return error_response(
                message="Invalid Pathao webhook signature.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        resp = success_response(
            data={"received": True},
            message="Pathao webhook processed.",
            http_status=status.HTTP_202_ACCEPTED,
        )
        if secret:
            resp["X-Pathao-Merchant-Webhook-Integration-Secret"] = secret
        return resp


def _finalize_stripe_subscription(
    *, tran_id: str, validation: dict, outcome: str
) -> str:
    """Apply Stripe Checkout validation or cancellation to a TenantSubscriptionInvoice."""
    from decimal import Decimal, InvalidOperation

    with schema_context(get_public_schema_name()):
        invoice = TenantSubscriptionInvoice.objects.filter(tran_id=tran_id).first()
        if invoice is None:
            return "failed"
        if invoice.status == TenantSubscriptionInvoice.STATUS_SUCCESS:
            return "success"
        if outcome != "success":
            invoice.status = (
                TenantSubscriptionInvoice.STATUS_CANCELLED
                if outcome == "cancel"
                else TenantSubscriptionInvoice.STATUS_FAILED
            )
            invoice.save(update_fields=["status", "updated_at"])
            return "cancelled" if outcome == "cancel" else "failed"

        if str(validation.get("status") or "").upper() != "VALID":
            invoice.status = TenantSubscriptionInvoice.STATUS_FAILED
            invoice.gateway_response = {
                **(invoice.gateway_response or {}),
                "stripe_validation": validation,
            }
            invoice.save(update_fields=["status", "gateway_response", "updated_at"])
            return "failed"

        try:
            paid_amount = Decimal(str(validation.get("amount") or "0"))
        except (InvalidOperation, TypeError):
            return "failed"
        if abs(paid_amount - invoice.amount) > Decimal("0.01"):
            return "failed"
        paid_currency = str(validation.get("currency") or invoice.currency).upper()
        if paid_currency != invoice.currency.upper():
            return "failed"

        invoice.status = TenantSubscriptionInvoice.STATUS_SUCCESS
        invoice.validated_at = timezone.now()
        invoice.gateway_response = {
            **(invoice.gateway_response or {}),
            "stripe_session_id": validation.get("session_id", ""),
            "stripe_payment_intent": validation.get("payment_intent", ""),
            "stripe_validation": validation,
        }
        invoice.save(
            update_fields=["status", "validated_at", "gateway_response", "updated_at"]
        )
        activate_tenant_subscription(invoice)
        return "success"


def _finalize_stripe_storefront(
    *, schema_name: str, tran_id: str, validation: dict, outcome: str
) -> tuple[str, str]:
    """Apply Stripe Checkout validation or cancellation to a storefront EcommerceOrder.

    Returns ``(order_number, outcome_label)``.
    """
    from decimal import Decimal, InvalidOperation

    with schema_context(schema_name):
        txn = PaymentTransaction.objects.filter(
            tran_id=tran_id, source_type="ecommerce_order"
        ).first()
        if txn is None:
            return "", "failed"
        order = EcommerceOrder.objects.filter(id=txn.source_id).first()
        if order is None:
            return "", "failed"
        order_num = order.order_number

        if txn.status == PaymentTransaction.STATUS_SUCCESS:
            return order_num, "success"

        if outcome != "success":
            txn.status = (
                PaymentTransaction.STATUS_CANCELLED
                if outcome == "cancel"
                else PaymentTransaction.STATUS_FAILED
            )
            txn.save(update_fields=["status", "updated_at"])
            if order.status == EcommerceOrder.STATUS_PENDING_PAYMENT:
                release_order_stock(order, note=f"Stripe checkout {outcome}")
                order.status = EcommerceOrder.STATUS_CANCELLED
                order.save(update_fields=["status", "updated_at"])
            return order_num, "cancelled" if outcome == "cancel" else "failed"

        if str(validation.get("status") or "").upper() != "VALID":
            txn.status = PaymentTransaction.STATUS_FAILED
            txn.gateway_response = validation
            txn.save(update_fields=["status", "gateway_response", "updated_at"])
            if order.status == EcommerceOrder.STATUS_PENDING_PAYMENT:
                release_order_stock(order, note="Stripe payment not completed")
                order.status = EcommerceOrder.STATUS_CANCELLED
                order.save(update_fields=["status", "updated_at"])
            return order_num, "failed"

        try:
            paid_amount = Decimal(str(validation.get("amount") or "0"))
        except (InvalidOperation, TypeError):
            return order_num, "failed"
        if abs(paid_amount - Decimal(order.grand_total)) > Decimal("0.01"):
            return order_num, "failed"
        paid_currency = str(validation.get("currency") or order.currency).upper()
        if paid_currency != order.currency.upper():
            return order_num, "failed"

        txn.status = PaymentTransaction.STATUS_SUCCESS
        txn.val_id = str(
            validation.get("payment_intent") or validation.get("session_id") or ""
        )
        txn.validated_at = timezone.now()
        txn.gateway_response = validation
        txn.save()
        confirm_paid_order(order)
        return order_num, "success"


class StripeCallbackView(APIView):
    """Handle Stripe Hosted Checkout return redirects for SaaS subscriptions & storefront orders."""

    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Verify Stripe Checkout Session and finalize SaaS subscription or storefront order",
    )
    def get(self, request):
        scope = (request.query_params.get("scope") or "storefront").strip().lower()
        outcome = (request.query_params.get("outcome") or "success").strip().lower()
        tran_id = (request.query_params.get("tran_id") or "").strip()
        session_id = (request.query_params.get("session_id") or "").strip()
        schema_name = (request.query_params.get("schema") or "").strip()

        if scope == "subscription":
            if outcome != "success" or not session_id:
                return HttpResponseRedirect(
                    _tenant_subscription_redirect_url(tran_id, outcome or "failed")
                )
            with schema_context(get_public_schema_name()):
                pcfg = PlatformIntegrationConfig.objects.filter(
                    slug=SLUG_STRIPE
                ).first()
                if pcfg is None:
                    return HttpResponseRedirect(
                        _tenant_subscription_redirect_url(tran_id, "failed")
                    )
                pub = pcfg.public_config or {}
                sec = pcfg.get_secrets()
                svc = StripeService(
                    publishable_key=str(pub.get("publishable_key", "")),
                    secret_key=sec.get("secret_key", ""),
                    webhook_secret=sec.get("webhook_secret", ""),
                    is_sandbox=pcfg.is_sandbox,
                )
            try:
                validation = svc.validate(session_id)
            except Exception:
                return HttpResponseRedirect(
                    _tenant_subscription_redirect_url(tran_id, "failed")
                )
            validated_tran = str(validation.get("tran_id") or "").strip()
            if not validated_tran or (tran_id and validated_tran != tran_id):
                return HttpResponseRedirect(
                    _tenant_subscription_redirect_url(tran_id, "failed")
                )
            with schema_context(get_public_schema_name()):
                if TenantSubscriptionInvoice.objects.filter(val_id=session_id).exclude(
                    tran_id=validated_tran
                ).exists():
                    return HttpResponseRedirect(
                        _tenant_subscription_redirect_url(validated_tran, "failed")
                    )
            final = _finalize_stripe_subscription(
                tran_id=validated_tran,
                validation=validation,
                outcome="success",
            )
            if final == "success":
                with schema_context(get_public_schema_name()):
                    TenantSubscriptionInvoice.objects.filter(
                        tran_id=validated_tran, val_id__isnull=True
                    ).update(val_id=session_id)
            return HttpResponseRedirect(
                _tenant_subscription_redirect_url(validated_tran, final)
            )

        from apps.tenancy.models import Tenant

        target_schema = schema_name or getattr(
            getattr(request, "tenant", None), "schema_name", ""
        )
        if not target_schema or target_schema == get_public_schema_name():
            return HttpResponseRedirect("/store/order?payment=failed")

        with schema_context(get_public_schema_name()):
            if not Tenant.objects.filter(schema_name=target_schema).exists():
                return HttpResponseRedirect("/store/order?payment=failed")

        if outcome != "success" or not session_id:
            return HttpResponseRedirect(f"/store/order?payment={outcome or 'failed'}")

        with schema_context(target_schema):
            tcfg = TenantIntegrationConfig.objects.filter(slug=SLUG_STRIPE).first()
            if tcfg is None:
                return HttpResponseRedirect("/store/order?payment=failed")
            pub = tcfg.public_config or {}
            sec = tcfg.get_secrets()
            svc = StripeService(
                publishable_key=str(pub.get("publishable_key", "")),
                secret_key=sec.get("secret_key", ""),
                webhook_secret=sec.get("webhook_secret", ""),
                is_sandbox=tcfg.is_sandbox,
            )
        try:
            validation = svc.validate(session_id)
        except Exception:
            return HttpResponseRedirect("/store/order?payment=failed")

        validated_tran = str(validation.get("tran_id") or "").strip()
        if not validated_tran or (tran_id and validated_tran != tran_id):
            return HttpResponseRedirect("/store/order?payment=failed")
        with schema_context(target_schema):
            if PaymentTransaction.objects.filter(val_id=session_id).exclude(
                tran_id=validated_tran
            ).exists():
                return HttpResponseRedirect("/store/order?payment=failed")

        order_num, final = _finalize_stripe_storefront(
            schema_name=target_schema,
            tran_id=validated_tran,
            validation=validation,
            outcome="success",
        )
        qs = urllib.parse.urlencode(
            {k: v for k, v in (("order", order_num), ("payment", final)) if v}
        )
        return HttpResponseRedirect(f"/store/order?{qs}")


def _extract_stripe_session_validation(session_obj: dict) -> dict:
    from apps.integrations.services.stripe_service import from_stripe_minor_units

    currency = str(session_obj.get("currency") or "usd").upper()
    amount = from_stripe_minor_units(session_obj.get("amount_total") or 0, currency)
    payment_status = str(session_obj.get("payment_status") or "").lower()
    metadata = (
        session_obj.get("metadata") if isinstance(session_obj.get("metadata"), dict) else {}
    )
    tran_id = str(
        session_obj.get("client_reference_id") or metadata.get("tran_id") or ""
    ).strip()
    return {
        "status": "VALID" if payment_status == "paid" else "FAILED",
        "payment_status": payment_status,
        "amount": str(amount),
        "currency": currency,
        "tran_id": tran_id,
        "session_id": str(session_obj.get("id") or ""),
        "payment_intent": str(session_obj.get("payment_intent") or ""),
        "metadata": metadata,
    }


class StripePlatformWebhookView(APIView):
    """Receive signed Stripe webhooks for Platform SaaS subscription payments."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "integrations_webhook"

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Receive Stripe webhook for Platform SaaS subscription billing",
    )
    def post(self, request):
        raw_body = request.body or b""
        sig_header = request.headers.get("Stripe-Signature") or ""
        with schema_context(get_public_schema_name()):
            pcfg = PlatformIntegrationConfig.objects.filter(slug=SLUG_STRIPE).first()
            webhook_secret = pcfg.get_secrets().get("webhook_secret", "") if pcfg else ""
        if not verify_stripe_webhook_signature(
            raw_body=raw_body,
            sig_header=sig_header,
            webhook_secret=webhook_secret,
        ):
            return error_response(
                message="Invalid Stripe webhook signature.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        try:
            event = json.loads(raw_body.decode("utf-8"))
        except Exception:
            return error_response(
                message="Invalid webhook payload.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        event_type = str(event.get("type") or "")
        session_obj = (event.get("data") or {}).get("object") or {}
        if event_type == "checkout.session.completed":
            validation = _extract_stripe_session_validation(session_obj)
            if validation["tran_id"]:
                _finalize_stripe_subscription(
                    tran_id=validation["tran_id"],
                    validation=validation,
                    outcome="success",
                )
        elif event_type == "checkout.session.expired":
            validation = _extract_stripe_session_validation(session_obj)
            if validation["tran_id"]:
                _finalize_stripe_subscription(
                    tran_id=validation["tran_id"],
                    validation=validation,
                    outcome="cancel",
                )
        return success_response(data={"received": True}, message="Stripe webhook processed.")


class StripeTenantWebhookView(APIView):
    """Receive signed Stripe webhooks for a Tenant's storefront orders."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "integrations_webhook"

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Receive Stripe webhook for Tenant storefront checkout orders",
    )
    def post(self, request, tenant_slug: str):
        with schema_context(get_public_schema_name()):
            tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            return error_response(
                message="Tenant not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        raw_body = request.body or b""
        sig_header = request.headers.get("Stripe-Signature") or ""
        with schema_context(tenant.schema_name):
            tcfg = TenantIntegrationConfig.objects.filter(slug=SLUG_STRIPE).first()
            webhook_secret = tcfg.get_secrets().get("webhook_secret", "") if tcfg else ""
        if not verify_stripe_webhook_signature(
            raw_body=raw_body,
            sig_header=sig_header,
            webhook_secret=webhook_secret,
        ):
            return error_response(
                message="Invalid Stripe webhook signature.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        try:
            event = json.loads(raw_body.decode("utf-8"))
        except Exception:
            return error_response(
                message="Invalid webhook payload.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        event_type = str(event.get("type") or "")
        session_obj = (event.get("data") or {}).get("object") or {}
        if event_type == "checkout.session.completed":
            validation = _extract_stripe_session_validation(session_obj)
            if validation["tran_id"]:
                _finalize_stripe_storefront(
                    schema_name=tenant.schema_name,
                    tran_id=validation["tran_id"],
                    validation=validation,
                    outcome="success",
                )
        elif event_type == "checkout.session.expired":
            validation = _extract_stripe_session_validation(session_obj)
            if validation["tran_id"]:
                _finalize_stripe_storefront(
                    schema_name=tenant.schema_name,
                    tran_id=validation["tran_id"],
                    validation=validation,
                    outcome="cancel",
                )
        return success_response(data={"received": True}, message="Stripe webhook processed.")


class MetaOAuthStartView(APIView):
    """Initiate 'Login with Facebook / Meta' OAuth 2.0 redirect."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "integrations_oauth"

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Initiate Facebook / Meta OAuth login redirect",
    )
    def get(self, request):
        from apps.integrations.services.meta_oauth import (
            PORTAL_STOREFRONT as META_STOREFRONT,
            build_meta_login_authorize_url,
        )

        portal = (request.query_params.get("portal") or META_STOREFRONT).strip()
        next_path = (request.query_params.get("next") or "").strip()
        tenant = getattr(request, "tenant", None)
        if tenant is not None and tenant.schema_name == get_public_schema_name():
            tenant = None
        try:
            auth_url = build_meta_login_authorize_url(
                request=request,
                portal=portal,
                tenant=tenant,
                next_path=next_path,
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        return HttpResponseRedirect(auth_url)


class MetaOAuthCallbackView(APIView):
    """Handle Facebook / Meta Login OAuth callback and redirect with single-use handoff code."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "integrations_oauth"

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Handle Facebook / Meta Login OAuth callback",
    )
    def get(self, request):
        from apps.integrations.services.meta_oauth import complete_meta_login_callback

        err = (request.query_params.get("error") or "").strip()
        code = (request.query_params.get("code") or "").strip()
        state = (request.query_params.get("state") or "").strip()
        if err or not code or not state:
            msg = urllib.parse.quote(err or "meta_auth_cancelled")
            return HttpResponseRedirect(f"/login?error={msg}")
        try:
            result = complete_meta_login_callback(code=code, state=state)
        except Exception as exc:
            msg = urllib.parse.quote(str(exc)[:180])
            return HttpResponseRedirect(f"/login?error={msg}")
        return HttpResponseRedirect(result["redirect_url"])


class MetaOAuthHandoffExchangeView(APIView):
    """Exchange single-use Meta Login handoff code for HttpOnly session cookies."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "integrations_oauth"

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Exchange Facebook / Meta Login handoff code for HttpOnly cookies",
    )
    def post(self, request):
        from apps.integrations.services.meta_oauth import consume_meta_handoff

        code = str((request.data or {}).get("code") or "").strip()
        payload = consume_meta_handoff(code)
        if not payload:
            return error_response(
                message="Invalid or expired Facebook login handoff code.",
                error_code=str(ErrorCode.INVALID_CREDENTIALS),
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        portal = payload.get("portal")
        target_schema = payload.get("tenant_schema") or get_public_schema_name()

        if portal == PORTAL_PLATFORM:
            with schema_context(get_public_schema_name()):
                user = User.objects.filter(
                    id=payload.get("user_id"), is_active=True
                ).first()
                if user is None:
                    return error_response(
                        message="Platform user not found.",
                        error_code=str(ErrorCode.INVALID_CREDENTIALS),
                        http_status=status.HTTP_401_UNAUTHORIZED,
                    )
                user.last_login = timezone.now()
                user.save(update_fields=["last_login", "updated_at"])
                access, refresh = PlatformAuthService._issue_tokens(user)
                response = success_response(
                    data={"portal": PORTAL_PLATFORM, "email": user.email},
                    message="Signed in with Facebook.",
                )
                set_platform_auth_cookies(response, access=access, refresh=refresh)
                return response

        if portal == PORTAL_TENANT_STAFF:
            with schema_context(get_public_schema_name()):
                tenant_obj = Tenant.objects.filter(schema_name=target_schema).first()
            with schema_context(target_schema):
                user = User.objects.filter(
                    id=payload.get("user_id"), is_active=True
                ).first()
                if user is None:
                    return error_response(
                        message="Tenant user not found.",
                        error_code=str(ErrorCode.INVALID_CREDENTIALS),
                        http_status=status.HTTP_401_UNAUTHORIZED,
                    )
                user.last_login = timezone.now()
                user.save(update_fields=["last_login", "updated_at"])
                refresh = RefreshToken.for_user(user)
                refresh["tenant_schema"] = target_schema
                refresh["tenant_name"] = tenant_obj.name if tenant_obj else target_schema
                refresh["tenant_domain"] = request.get_host().split(":", 1)[0]
                access = refresh.access_token
                access["tenant_schema"] = target_schema
                response = success_response(
                    data={"portal": PORTAL_TENANT_STAFF, "email": user.email},
                    message="Signed in with Facebook.",
                )
                set_auth_cookies(response, access=str(access), refresh=str(refresh))
                return response

        if portal == PORTAL_STOREFRONT:
            with schema_context(target_schema):
                account = CustomerAccount.objects.filter(
                    id=payload.get("account_id"), is_active=True
                ).first()
                if account is None:
                    return error_response(
                        message="Customer account not found.",
                        error_code=str(ErrorCode.INVALID_CREDENTIALS),
                        http_status=status.HTTP_401_UNAUTHORIZED,
                    )
                raw = create_customer_session(account, request)
                response = success_response(
                    data={"portal": PORTAL_STOREFRONT, "email": account.email},
                    message="Signed in with Facebook.",
                )
                set_customer_session_cookie(response, raw, max_age=14 * 24 * 3600)
                return response

        return error_response(
            message="Unsupported OAuth portal.",
            error_code=str(ErrorCode.VALIDATION_ERROR),
            http_status=status.HTTP_400_BAD_REQUEST,
        )


class MetaDataDeletionView(APIView):
    """Meta App Review required Data Deletion Callback."""

    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Process signed Meta Data Deletion callback",
    )
    def post(self, request):
        from apps.integrations.services.meta_oauth import process_meta_data_deletion

        signed_request = str(
            (request.data.get("signed_request") if isinstance(request.data, dict) else "")
            or request.POST.get("signed_request")
            or ""
        ).strip()
        try:
            result = process_meta_data_deletion(signed_request)
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        from rest_framework.response import Response

        return Response(result, status=status.HTTP_200_OK)


class MetaChannelOAuthCallbackView(APIView):
    """Handle Meta Studio OAuth callback for Facebook Page, Instagram Business & WhatsApp."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "integrations_oauth"

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Handle Meta channel connection OAuth callback",
    )
    def get(self, request):
        from apps.integrations.services.meta.facebook import (
            complete_meta_channel_oauth_callback,
        )

        err = (request.query_params.get("error") or "").strip()
        code = (request.query_params.get("code") or "").strip()
        state = (request.query_params.get("state") or "").strip()
        if err or not code or not state:
            msg = urllib.parse.quote(err or "meta_connect_cancelled")
            return HttpResponseRedirect(f"/dashboard/meta?error={msg}")
        try:
            res = complete_meta_channel_oauth_callback(code=code, state=state)
        except Exception as exc:
            msg = urllib.parse.quote(str(exc)[:180])
            return HttpResponseRedirect(f"/dashboard/meta?error={msg}")
        return HttpResponseRedirect(res["redirect_url"])


class ThreadsOAuthCallbackView(APIView):
    """Handle Meta Threads OAuth callback."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "integrations_oauth"

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Handle Threads channel OAuth callback",
    )
    def get(self, request):
        from apps.integrations.services.meta.threads import (
            complete_threads_oauth_callback,
        )

        err = (request.query_params.get("error") or "").strip()
        code = (request.query_params.get("code") or "").strip()
        state = (request.query_params.get("state") or "").strip()
        if err or not code or not state:
            msg = urllib.parse.quote(err or "threads_connect_cancelled")
            return HttpResponseRedirect(f"/dashboard/meta/threads?error={msg}")
        try:
            res = complete_threads_oauth_callback(code=code, state=state)
        except Exception as exc:
            msg = urllib.parse.quote(str(exc)[:180])
            return HttpResponseRedirect(f"/dashboard/meta/threads?error={msg}")
        return HttpResponseRedirect(res["redirect_url"])


class MetaWebhookView(APIView):
    """Unified signed Meta Webhook endpoint (Facebook Page, Instagram, WhatsApp)."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "integrations_webhook"

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Verify Meta Webhook subscription challenge (hub.challenge)",
    )
    def get(self, request):
        from django.http import HttpResponse
        from apps.integrations.registry import SLUG_META_SUITE
        from apps.integrations.services.gating import resolve_meta_app_credentials

        mode = (request.query_params.get("hub.mode") or "").strip()
        token = (request.query_params.get("hub.verify_token") or "").strip()
        challenge = (request.query_params.get("hub.challenge") or "").strip()
        creds = resolve_meta_app_credentials(SLUG_META_SUITE)
        if mode == "subscribe" and token and token == creds["webhook_verify_token"]:
            return HttpResponse(challenge, content_type="text/plain", status=200)
        return error_response(
            message="Invalid Meta webhook verification token.",
            error_code=str(ErrorCode.PERMISSION_DENIED),
            http_status=status.HTTP_403_FORBIDDEN,
        )

    @extend_schema(
        tags=["Integrations - Public"],
        summary="Receive signed Meta webhook events (Messenger, IG DM, WhatsApp, Comments)",
    )
    def post(self, request):
        from apps.integrations.registry import SLUG_META_SUITE
        from apps.integrations.services.gating import resolve_meta_app_credentials
        from apps.integrations.services.meta.client import verify_meta_webhook_signature
        from apps.integrations.services.meta.inbox_and_webhooks import (
            process_meta_webhook_payload,
        )

        raw_body = request.body or b""
        sig_header = request.headers.get("X-Hub-Signature-256") or ""
        creds = resolve_meta_app_credentials(SLUG_META_SUITE)
        if not verify_meta_webhook_signature(
            raw_body=raw_body,
            sig_header=sig_header,
            app_secret=creds["app_secret"],
        ):
            return error_response(
                message="Invalid Meta webhook signature.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=status.HTTP_403_FORBIDDEN,
            )
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except Exception:
            return error_response(
                message="Invalid webhook JSON payload.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        stats = process_meta_webhook_payload(payload if isinstance(payload, dict) else {})
        return success_response(
            data={"received": True, **stats}, message="Meta webhook processed."
        )
