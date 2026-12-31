"""Storefront builder (themes, draft/publish, pages, navigation, shipping, media)
and extended customer account/cart/invoice endpoints."""

from __future__ import annotations

import hmac
import secrets

from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.access.permissions import HasFeaturePermission
from apps.ecommerce.auth import (
    get_account_from_request,
    get_cart_token_from_request,
    hash_secret,
    set_cart_cookie,
)
from apps.ecommerce.models import (
    CustomerAccount,
    CustomerAddress,
    EcommerceOrder,
    ShippingMethod,
    StorefrontNavigation,
    StorefrontPage,
    StorefrontSettings,
)
from apps.ecommerce.serializers import (
    AddressSerializer,
    ShippingMethodSerializer,
    StorefrontNavigationSerializer,
    StorefrontPageSerializer,
    StorefrontSettingsSerializer,
)
from apps.ecommerce.services.access import get_storefront_settings
from apps.ecommerce.services.cart import get_or_create_cart, sync_offline_cart
from apps.ecommerce.services.checkout import quote_cart
from apps.ecommerce.services.invoice_pdf import build_ecommerce_invoice_pdf
from apps.ecommerce.services.tracking import has_order_tracking_token
from apps.ecommerce.views.storefront import _guard_storefront
from shared.responses import error_response, list_success_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.services.asset_attachment import (
    AssetAttachmentService,
    serialize_asset_summary,
)
from shared.tenancy.helpers import scope_queryset_by_branch_access

THEME_CATALOG = [
    {
        "id": StorefrontSettings.THEME_SUPERMARKET,
        "name": "Modern Supermarket",
        "category": "High-Volume Grocery",
        "description": "High-density department navigation, quick-add aisle grids, and fresh weekly deals banners built for supermarkets.",
        "preview_image": "/themes/supermarket-preview.svg",
        "supports": ["department_rail", "quick_add", "deal_strip", "aisle_search"],
    },
    {
        "id": StorefrontSettings.THEME_MINIMAL,
        "name": "Minimal Commerce",
        "category": "Editorial Retail",
        "description": "Restrained typography, generous negative space, centered wordmark header, and lookbook product grids.",
        "preview_image": "/themes/minimal-preview.svg",
        "supports": ["centered_header", "lookbook_hero", "clean_grid"],
    },
    {
        "id": StorefrontSettings.THEME_BOUTIQUE,
        "name": "Premium Boutique",
        "category": "Specialty & Artisanal",
        "description": "Asymmetric editorial split hero, curated collections, refined serif headings, and sticky split product details.",
        "preview_image": "/themes/boutique-preview.svg",
        "supports": ["split_hero", "curated_collections", "sticky_pdp"],
    },
    {
        "id": StorefrontSettings.THEME_MARKETPLACE,
        "name": "Grocery Marketplace",
        "category": "Multi-Category Catalog",
        "description": "Prominent omnibox mega-search, category icon ribbon, flash-deals mosaic, and dense faceted filtering.",
        "preview_image": "/themes/marketplace-preview.svg",
        "supports": ["mega_search", "category_ribbon", "deals_mosaic", "faceted_rail"],
    },
]


class StorefrontThemesView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return success_response(
            data={"items": THEME_CATALOG},
            message="Storefront themes retrieved.",
        )


class StorefrontPagePublicView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_public"

    def get(self, request, slug):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        page = StorefrontPage.objects.filter(slug=slug, is_published=True).first()
        if page is None:
            return error_response(
                message="Page not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=404,
            )
        return success_response(data=StorefrontPageSerializer(page).data)


class StorefrontShippingMethodsPublicView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_public"

    def get(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        methods = ShippingMethod.objects.filter(is_active=True).select_related("branch")
        items = ShippingMethodSerializer(methods, many=True).data
        if not items:
            sf = get_storefront_settings()
            items = [
                {
                    "id": None,
                    "name": "Standard Delivery",
                    "code": "standard",
                    "method_type": ShippingMethod.TYPE_STANDARD,
                    "description": "Standard store delivery",
                    "price": str(sf.flat_delivery_fee),
                    "free_above": None,
                    "estimated_days": "1-3 business days",
                    "is_active": True,
                }
            ]
        return list_success_response(items=items)


class StorefrontCartCouponView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_cart"

    def post(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        account = get_account_from_request(request)
        cart, new_cookie = get_or_create_cart(
            account=account, cart_cookie=get_cart_token_from_request(request)
        )
        settings_row = get_storefront_settings()
        branch = settings_row.default_branch
        if branch is None:
            from apps.branch.models import Branch

            branch = Branch.objects.order_by("created_at").first()
        coupon_code = str(request.data.get("coupon_code") or "").strip()
        shipping_method_id = request.data.get("shipping_method_id") or None
        quote = (
            quote_cart(
                cart,
                branch=branch,
                coupon_code=coupon_code,
                shipping_method_id=shipping_method_id,
            )
            if branch
            else {"lines": [], "grand_total": "0"}
        )
        resp = success_response(
            data={"cart_id": str(cart.id), "item_count": cart.items.count(), **quote},
            message="Coupon applied." if coupon_code else "Quote updated.",
        )
        if new_cookie:
            set_cart_cookie(resp, new_cookie)
        return resp


class StorefrontCartSyncView(APIView):
    """Offline PWA cart synchronization endpoint."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_cart"

    def put(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        items_payload = request.data.get("items")
        if not isinstance(items_payload, list):
            return error_response(
                message="items array is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        account = get_account_from_request(request)
        cart, new_cookie = get_or_create_cart(
            account=account, cart_cookie=get_cart_token_from_request(request)
        )
        settings_row = get_storefront_settings()
        branch = settings_row.default_branch
        if branch is None:
            from apps.branch.models import Branch

            branch = Branch.objects.order_by("created_at").first()
        adjustments = sync_offline_cart(
            cart, items_payload=items_payload, branch=branch
        )
        quote = quote_cart(cart, branch=branch) if branch else {"lines": [], "grand_total": "0"}
        payload = {
            "cart_id": str(cart.id),
            "item_count": cart.items.count(),
            "adjustments": adjustments,
            **quote,
        }
        if new_cookie:
            payload["cart_token"] = new_cookie
        resp = success_response(data=payload, message="Cart synchronized.")
        if new_cookie:
            set_cart_cookie(resp, new_cookie)
        return resp


class StorefrontAddressListCreateView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        account = get_account_from_request(request)
        if account is None:
            return error_response(
                message="Not signed in.",
                error_code=str(ErrorCode.AUTHENTICATION_REQUIRED),
                http_status=401,
            )
        rows = CustomerAddress.objects.filter(account=account).order_by(
            "-is_default", "-created_at"
        )
        return list_success_response(items=AddressSerializer(rows, many=True).data)

    def post(self, request):
        account = get_account_from_request(request)
        if account is None:
            return error_response(
                message="Not signed in.",
                error_code=str(ErrorCode.AUTHENTICATION_REQUIRED),
                http_status=401,
            )
        serializer = AddressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data.get("is_default"):
            CustomerAddress.objects.filter(account=account, is_default=True).update(
                is_default=False
            )
        addr = serializer.save(account=account, is_published=True)
        return success_response(
            data=AddressSerializer(addr).data,
            message="Address saved.",
            http_status=status.HTTP_201_CREATED,
        )


class StorefrontAddressDetailView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def patch(self, request, pk):
        account = get_account_from_request(request)
        if account is None:
            return error_response(
                message="Not signed in.",
                error_code=str(ErrorCode.AUTHENTICATION_REQUIRED),
                http_status=401,
            )
        addr = CustomerAddress.objects.filter(pk=pk, account=account).first()
        if addr is None:
            return error_response(
                message="Address not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=404,
            )
        serializer = AddressSerializer(addr, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data.get("is_default"):
            CustomerAddress.objects.filter(account=account, is_default=True).exclude(
                pk=addr.pk
            ).update(is_default=False)
        addr = serializer.save()
        return success_response(data=AddressSerializer(addr).data, message="Address updated.")

    def delete(self, request, pk):
        account = get_account_from_request(request)
        if account is None:
            return error_response(
                message="Not signed in.",
                error_code=str(ErrorCode.AUTHENTICATION_REQUIRED),
                http_status=401,
            )
        addr = CustomerAddress.objects.filter(pk=pk, account=account).first()
        if addr is None:
            return error_response(
                message="Address not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=404,
            )
        addr.delete()
        return success_response(data={}, message="Address deleted.")


class StorefrontPasswordChangeView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        account = get_account_from_request(request)
        if account is None:
            return error_response(
                message="Not signed in.",
                error_code=str(ErrorCode.AUTHENTICATION_REQUIRED),
                http_status=401,
            )
        current = str(request.data.get("current_password") or "")
        new_pw = str(request.data.get("new_password") or "")
        if len(new_pw) < 8:
            return error_response(
                message="New password must be at least 8 characters.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        if not check_password(current, account.password_hash):
            return error_response(
                message="Current password is incorrect.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        account.password_hash = make_password(new_pw)
        account.save(update_fields=["password_hash", "updated_at"])
        from apps.ecommerce.auth import CUSTOMER_SESSION_COOKIE, hash_token
        from apps.ecommerce.models import CustomerSession

        current_raw = (
            request.COOKIES.get(CUSTOMER_SESSION_COOKIE)
            or request.META.get("HTTP_X_STORE_SESSION")
            or ""
        ).strip()
        qs = CustomerSession.objects.filter(account=account)
        if current_raw:
            qs = qs.exclude(token_hash=hash_token(current_raw))
        qs.delete()
        return success_response(data={}, message="Password updated.")


class StorefrontPasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_auth"

    def post(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        email = str(request.data.get("email") or "").strip().lower()
        account = CustomerAccount.objects.filter(email__iexact=email).first()
        if account is not None:
            token = secrets.token_urlsafe(32)
            tenant_schema = getattr(request.tenant, "schema_name", "public")
            cache.set(
                f"storefront:pwreset:{tenant_schema}:{token}",
                str(account.id),
                timeout=3600,
            )
        return success_response(
            data={},
            message="If an account exists for that email, password reset instructions have been sent.",
        )


class StorefrontPasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_auth"

    def post(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        token = str(request.data.get("token") or "").strip()
        new_pw = str(request.data.get("password") or "")
        if not token or len(new_pw) < 8:
            return error_response(
                message="Valid token and password (min 8 characters) are required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        tenant_schema = getattr(request.tenant, "schema_name", "public")
        key = f"storefront:pwreset:{tenant_schema}:{token}"
        account_id = cache.get(key)
        if not account_id:
            return error_response(
                message="Invalid or expired reset token.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        account = CustomerAccount.objects.filter(pk=account_id).first()
        if account is None:
            return error_response(
                message="Account not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=404,
            )
        account.password_hash = make_password(new_pw)
        account.save(update_fields=["password_hash", "updated_at"])
        from apps.ecommerce.models import CustomerSession

        CustomerSession.objects.filter(account=account).delete()
        cache.delete(key)
        return success_response(data={}, message="Password reset successful.")


class StorefrontOrderInvoicePdfView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, order_id):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        order = (
            EcommerceOrder.objects.prefetch_related("lines")
            .filter(pk=order_id)
            .first()
        )
        if order is None:
            return error_response(
                message="Order not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=404,
            )
        token = request.query_params.get("token") or ""
        account = get_account_from_request(request)
        allowed = bool(account and order.account_id == account.id) or has_order_tracking_token(
            order, token
        )
        if token and order.guest_access_hash:
            allowed = allowed or hmac.compare_digest(
                order.guest_access_hash, hash_secret(token)
            )
        if not allowed:
            return error_response(
                message="Order access token is required.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=403,
            )
        pdf_bytes = build_ecommerce_invoice_pdf(
            order, store_name=getattr(request.tenant, "name", "SuperMart Store")
        )
        resp = HttpResponse(pdf_bytes, content_type="application/pdf")
        disp = "attachment" if request.query_params.get("download") == "1" else "inline"
        resp["Content-Disposition"] = f'{disp}; filename="invoice-{order.order_number}.pdf"'
        return resp


class AdminOrderInvoicePdfView(APIView):
    permission_classes = [HasFeaturePermission.require("ecommerce_orders", "view")]

    def get(self, request, order_id):
        order = (
            scope_queryset_by_branch_access(
                EcommerceOrder.objects.prefetch_related("lines"),
                request.user,
                branch_field="branch_id",
            )
            .filter(pk=order_id)
            .first()
        )
        if order is None:
            return error_response(
                message="Order not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=404,
            )
        pdf_bytes = build_ecommerce_invoice_pdf(
            order, store_name=getattr(request.tenant, "name", "SuperMart Store")
        )
        resp = HttpResponse(pdf_bytes, content_type="application/pdf")
        disp = "attachment" if request.query_params.get("download") == "1" else "inline"
        resp["Content-Disposition"] = f'{disp}; filename="invoice-{order.order_number}.pdf"'
        return resp


class AdminStorefrontPublishView(APIView):
    permission_classes = [HasFeaturePermission.require("storefront", "edit")]

    def post(self, request):
        from apps.access.services.permissions import user_can
        from apps.tenancy.services import is_feature_enabled_for_tenant

        sf = get_storefront_settings()
        tenant = getattr(request, "tenant", None)
        can_custom_name = bool(
            tenant
            and is_feature_enabled_for_tenant(tenant, "custom_store_name")
            and user_can(request.user, "custom_store_name", "edit")
        )
        can_custom_colors = bool(
            tenant
            and is_feature_enabled_for_tenant(tenant, "custom_theme_color")
            and user_can(request.user, "custom_theme_color", "edit")
        )
        if isinstance(request.data.get("draft_config"), dict):
            incoming = dict(request.data["draft_config"])
            existing = dict(sf.draft_config or {})
            if not can_custom_name:
                for key in ("storeName", "store_name"):
                    if key in existing:
                        incoming[key] = existing[key]
                    else:
                        incoming.pop(key, None)
            if not can_custom_colors:
                for key in ("primaryColor", "secondaryColor", "primary_color", "secondary_color"):
                    if key in existing:
                        incoming[key] = existing[key]
                    else:
                        incoming.pop(key, None)
            sf.draft_config = incoming
        if request.data.get("active_theme") in {c[0] for c in StorefrontSettings.THEME_CHOICES}:
            sf.active_theme = request.data["active_theme"]
        sf.published_config = dict(sf.draft_config or {})
        sf.save(update_fields=["active_theme", "draft_config", "published_config", "updated_at"])
        return success_response(
            data=StorefrontSettingsSerializer(sf).data,
            message="Storefront changes published.",
        )


class AdminStorefrontResetDraftView(APIView):
    permission_classes = [HasFeaturePermission.require("storefront", "edit")]

    def post(self, request):
        sf = get_storefront_settings()
        sf.draft_config = dict(sf.published_config or {})
        sf.save(update_fields=["draft_config", "updated_at"])
        return success_response(
            data=StorefrontSettingsSerializer(sf).data,
            message="Draft reset to published configuration.",
        )


class AdminStorefrontLogoView(APIView):
    permission_classes = [
        HasFeaturePermission.require("storefront", "edit"),
        HasFeaturePermission.require("custom_logo", "edit"),
    ]
    parser_classes = [MultiPartParser]

    def put(self, request):
        return self._upload(request)

    def patch(self, request):
        return self._upload(request)

    def _upload(self, request):
        sf = get_storefront_settings()
        uploaded = request.FILES.get("file")
        if not uploaded:
            return error_response(
                message="No file provided.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        rel = AssetAttachmentService.attach_image(
            file=uploaded, parent=sf, role="logo", field_name="storefront_logo"
        )
        return success_response(
            data={"storefront_logo": serialize_asset_summary(rel.asset)},
            message="Storefront logo updated.",
        )

    def delete(self, request):
        sf = get_storefront_settings()
        AssetAttachmentService.remove_primary(
            parent=sf, role="logo", field_name="storefront_logo"
        )
        return success_response(
            data={"storefront_logo": None},
            message="Storefront logo removed.",
        )


class AdminStorefrontFaviconView(APIView):
    permission_classes = [
        HasFeaturePermission.require("storefront", "edit"),
        HasFeaturePermission.require("custom_logo", "edit"),
    ]
    parser_classes = [MultiPartParser]

    def put(self, request):
        return self._upload(request)

    def patch(self, request):
        return self._upload(request)

    def _upload(self, request):
        sf = get_storefront_settings()
        uploaded = request.FILES.get("file")
        if not uploaded:
            return error_response(
                message="No file provided.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        rel = AssetAttachmentService.attach_image(
            file=uploaded, parent=sf, role="thumbnail", field_name="storefront_favicon"
        )
        return success_response(
            data={"favicon": serialize_asset_summary(rel.asset)},
            message="Favicon updated.",
        )

    def delete(self, request):
        sf = get_storefront_settings()
        AssetAttachmentService.remove_primary(
            parent=sf, role="thumbnail", field_name="storefront_favicon"
        )
        return success_response(data={"favicon": None}, message="Favicon removed.")


class AdminStorefrontSocialCoverView(APIView):
    permission_classes = [
        HasFeaturePermission.require("storefront", "edit"),
        HasFeaturePermission.require("custom_logo", "edit"),
    ]
    parser_classes = [MultiPartParser]

    def put(self, request):
        return self._upload(request)

    def patch(self, request):
        return self._upload(request)

    def _upload(self, request):
        sf = get_storefront_settings()
        uploaded = request.FILES.get("file")
        if not uploaded:
            return error_response(
                message="No file provided.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        rel = AssetAttachmentService.attach_image(
            file=uploaded, parent=sf, role="cover", field_name="storefront_social_cover"
        )
        return success_response(
            data={"social_cover": serialize_asset_summary(rel.asset)},
            message="Social media cover updated.",
        )

    def delete(self, request):
        sf = get_storefront_settings()
        AssetAttachmentService.remove_primary(
            parent=sf, role="cover", field_name="storefront_social_cover"
        )
        return success_response(data={"social_cover": None}, message="Social media cover removed.")


class AdminStorefrontMediaUploadView(APIView):
    permission_classes = [HasFeaturePermission.require("storefront", "edit")]
    parser_classes = [MultiPartParser]

    def post(self, request):
        uploaded = request.FILES.get("file")
        if not uploaded:
            return error_response(
                message="No file provided.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        asset = AssetAttachmentService.upload_standalone_image(file=uploaded)
        return success_response(
            data=serialize_asset_summary(asset),
            message="Media uploaded.",
            http_status=status.HTTP_201_CREATED,
        )


class AdminStorefrontPageListCreateView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [HasFeaturePermission.require("storefront", "view")()]
        return [HasFeaturePermission.require("storefront", "edit")()]

    def get(self, request):
        pages = StorefrontPage.objects.all()
        return list_success_response(items=StorefrontPageSerializer(pages, many=True).data)

    def post(self, request):
        serializer = StorefrontPageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        page = serializer.save()
        return success_response(
            data=StorefrontPageSerializer(page).data,
            message="Page created.",
            http_status=status.HTTP_201_CREATED,
        )


class AdminStorefrontPageDetailView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [HasFeaturePermission.require("storefront", "view")()]
        return [HasFeaturePermission.require("storefront", "edit")()]

    def get(self, request, pk):
        page = get_object_or_404(StorefrontPage, pk=pk)
        return success_response(data=StorefrontPageSerializer(page).data)

    def patch(self, request, pk):
        page = get_object_or_404(StorefrontPage, pk=pk)
        serializer = StorefrontPageSerializer(page, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        page = serializer.save()
        return success_response(data=StorefrontPageSerializer(page).data, message="Page updated.")

    def delete(self, request, pk):
        page = get_object_or_404(StorefrontPage, pk=pk)
        page.delete()
        return success_response(data={}, message="Page deleted.")


class AdminStorefrontNavigationView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [HasFeaturePermission.require("storefront", "view")()]
        return [HasFeaturePermission.require("storefront", "edit")()]

    def get(self, request):
        header, _ = StorefrontNavigation.objects.get_or_create(
            location=StorefrontNavigation.LOCATION_HEADER,
            defaults={"items": [], "is_published": True},
        )
        footer, _ = StorefrontNavigation.objects.get_or_create(
            location=StorefrontNavigation.LOCATION_FOOTER,
            defaults={"items": [], "is_published": True},
        )
        return success_response(
            data={
                "header": StorefrontNavigationSerializer(header).data,
                "footer": StorefrontNavigationSerializer(footer).data,
            },
            message="Navigation retrieved.",
        )

    def put(self, request):
        location = str(request.data.get("location") or "header").lower()
        if location not in {
            StorefrontNavigation.LOCATION_HEADER,
            StorefrontNavigation.LOCATION_FOOTER,
        }:
            return error_response(
                message="location must be 'header' or 'footer'.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        items = request.data.get("items")
        if not isinstance(items, list):
            return error_response(
                message="items list is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        nav, _ = StorefrontNavigation.objects.update_or_create(
            location=location,
            defaults={"items": items, "is_published": True},
        )
        return success_response(
            data=StorefrontNavigationSerializer(nav).data,
            message="Navigation updated.",
        )


class AdminShippingMethodListCreateView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [HasFeaturePermission.require("storefront", "view")()]
        return [HasFeaturePermission.require("storefront", "edit")()]

    def get(self, request):
        rows = ShippingMethod.objects.select_related("branch").all()
        return list_success_response(items=ShippingMethodSerializer(rows, many=True).data)

    def post(self, request):
        serializer = ShippingMethodSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row = serializer.save(is_published=True)
        return success_response(
            data=ShippingMethodSerializer(row).data,
            message="Shipping method created.",
            http_status=status.HTTP_201_CREATED,
        )


class AdminShippingMethodDetailView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [HasFeaturePermission.require("storefront", "view")()]
        return [HasFeaturePermission.require("storefront", "edit")()]

    def get(self, request, pk):
        row = get_object_or_404(ShippingMethod, pk=pk)
        return success_response(data=ShippingMethodSerializer(row).data)

    def patch(self, request, pk):
        row = get_object_or_404(ShippingMethod, pk=pk)
        serializer = ShippingMethodSerializer(row, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        row = serializer.save()
        return success_response(
            data=ShippingMethodSerializer(row).data, message="Shipping method updated."
        )

    def delete(self, request, pk):
        row = get_object_or_404(ShippingMethod, pk=pk)
        row.delete()
        return success_response(data={}, message="Shipping method deleted.")
