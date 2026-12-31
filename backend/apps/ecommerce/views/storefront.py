from apps.ecommerce.services.tracking import has_order_tracking_token, order_tracking_path
from django.db.models import Q
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.ecommerce.auth import (
    authenticate_customer,
    create_customer_session,
    get_account_from_request,
    get_cart_token_from_request,
    hash_secret,
    register_customer,
    set_cart_cookie,
    set_customer_session_cookie,
    clear_customer_session_cookie,
)
from apps.ecommerce.models import ProductReview, Wishlist, WishlistItem
from apps.ecommerce.serializers import (
    CartItemWriteSerializer,
    CheckoutSerializer,
    ReviewWriteSerializer,
)
from apps.ecommerce.services.access import (
    get_storefront_settings,
    package_landing_customizable,
    resolved_storefront_layout,
    storefront_is_publicly_available,
)
from apps.ecommerce.services.cart import (
    add_item,
    clear_cart,
    get_or_create_cart,
    merge_guest_cart_into_account,
    remove_item,
    update_item_quantity,
)
from apps.ecommerce.services.catalog import (
    catalog_home_payload,
    published_products,
    serialize_category,
    serialize_product,
)
from apps.ecommerce.services.checkout import place_order, quote_cart
from apps.ecommerce.services.payments import (
    initiate_bkash_merchant,
    initiate_sslcommerz,
    initiate_stripe,
)
from apps.inventory.models import Category, Product, ProductPackage, ProductVariant
from shared.responses import error_response, list_success_response, success_response
from shared.responses.error_codes import ErrorCode


def _tenant_or_404(request):
    from django_tenants.utils import get_public_schema_name

    tenant = getattr(request, "tenant", None)
    if tenant is None or tenant.schema_name == get_public_schema_name():
        return None
    return tenant


def _guard_storefront(request):
    tenant = _tenant_or_404(request)
    if tenant is None:
        return error_response(
            message="No tenant context.",
            error_code=str(ErrorCode.NOT_FOUND),
            http_status=status.HTTP_404_NOT_FOUND,
        )
    if not storefront_is_publicly_available(tenant):
        return error_response(
            message="Storefront is not available.",
            error_code=str(ErrorCode.PERMISSION_DENIED),
            http_status=status.HTTP_403_FORBIDDEN,
        )
    return None


class StorefrontConfigView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_public"

    def get(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        settings_row = get_storefront_settings()
        tenant = request.tenant
        visibility, order = resolved_storefront_layout(tenant, settings_row)
        from apps.ecommerce.models import StorefrontNavigation
        from shared.services.asset_attachment import serialize_asset_summary

        nav_map = {
            row.location: row.items or []
            for row in StorefrontNavigation.objects.all()
        }
        try:
            company_logo = serialize_asset_summary(tenant.get_company_logo_asset())
        except Exception:
            company_logo = None
        try:
            storefront_logo = serialize_asset_summary(settings_row.get_logo_asset())
        except Exception:
            storefront_logo = None
        try:
            favicon = serialize_asset_summary(settings_row.get_favicon_asset())
        except Exception:
            favicon = None
        try:
            social_cover = serialize_asset_summary(settings_row.get_social_cover_asset())
        except Exception:
            social_cover = None

        preview_mode = (request.query_params.get("preview") or "").lower() == "draft"
        theme_config = (
            settings_row.draft_config
            if preview_mode and request.user and request.user.is_authenticated
            else settings_row.published_config
        ) or {}

        eff_primary, eff_secondary = (
            tenant.get_effective_brand_colors()
            if hasattr(tenant, "get_effective_brand_colors")
            else (
                getattr(tenant, "primary_color", "") or "",
                getattr(tenant, "secondary_color", "") or "",
            )
        )

        # Compute live entitled & active third-party storefront capabilities
        from apps.integrations.registry import (
            SLUG_BKASH_MERCHANT,
            SLUG_SSLCOMMERZ,
            SLUG_STRIPE,
        )
        from apps.integrations.services.bkash_personal import get_public_bkash_personal_info
        from apps.integrations.services.gating import is_plugin_runtime_ready
        from apps.integrations.services.google_oauth import (
            PORTAL_STOREFRONT,
            is_google_login_available,
        )
        from apps.integrations.services.meta.client import (
            get_public_meta_storefront_dock,
        )
        from apps.integrations.services.meta_oauth import is_meta_login_available

        sslcommerz_ready, _ = is_plugin_runtime_ready(tenant, SLUG_SSLCOMMERZ)
        stripe_ready, _ = is_plugin_runtime_ready(tenant, SLUG_STRIPE)
        bkash_merchant_ready, _ = is_plugin_runtime_ready(tenant, SLUG_BKASH_MERCHANT)
        bkash_personal_info = get_public_bkash_personal_info(tenant)
        google_oauth_enabled = is_google_login_available(
            portal=PORTAL_STOREFRONT, tenant=tenant
        )
        meta_oauth_enabled = is_meta_login_available(
            portal=PORTAL_STOREFRONT, tenant=tenant
        )
        social_dock = get_public_meta_storefront_dock(tenant)

        enabled_payment_methods: list[dict] = []
        if settings_row.cod_enabled:
            enabled_payment_methods.append(
                {
                    "id": "cod",
                    "label": "Cash on Delivery",
                    "description": "Pay with cash when your order arrives",
                }
            )
        if stripe_ready:
            enabled_payment_methods.append(
                {
                    "id": "stripe",
                    "label": "Stripe (Card / Apple Pay / Google Pay)",
                    "description": "Pay securely with credit or debit card via Stripe",
                }
            )
        if settings_row.sslcommerz_enabled and sslcommerz_ready:
            enabled_payment_methods.append(
                {
                    "id": "sslcommerz",
                    "label": "SSLCommerz Online Payment",
                    "description": "Cards, Mobile Banking & Net Banking",
                }
            )
        if bkash_merchant_ready:
            enabled_payment_methods.append(
                {
                    "id": "bkash_merchant",
                    "label": "bKash (Instant Payment)",
                    "description": "Pay securely via official bKash Checkout",
                }
            )
        if bkash_personal_info is not None:
            enabled_payment_methods.append(
                {
                    "id": "bkash_personal",
                    "label": "bKash Personal (Send Money)",
                    "description": "Send money via bKash app & submit TrxID",
                    "meta": bkash_personal_info,
                }
            )

        return success_response(
            data={
                "name": tenant.name,
                "slug": tenant.slug,
                "active_theme": settings_row.active_theme,
                "theme_config": theme_config,
                "company_logo": company_logo,
                "storefront_logo": storefront_logo,
                "favicon": favicon,
                "social_cover": social_cover,
                "navigation": {
                    "header": nav_map.get("header", []),
                    "footer": nav_map.get("footer", []),
                },
                "primary_color": eff_primary,
                "secondary_color": eff_secondary,
                "uses_platform_branding": bool(
                    getattr(tenant, "uses_platform_branding", True)
                ),
                "guest_checkout_enabled": settings_row.guest_checkout_enabled,
                "accounts_enabled": settings_row.accounts_enabled,
                "reviews_enabled": settings_row.reviews_enabled,
                "cod_enabled": settings_row.cod_enabled,
                "sslcommerz_enabled": bool(settings_row.sslcommerz_enabled and sslcommerz_ready),
                "stripe_enabled": stripe_ready,
                "bkash_merchant_enabled": bkash_merchant_ready,
                "bkash_personal_enabled": bkash_personal_info is not None,
                "bkash_personal_info": bkash_personal_info,
                "enabled_payment_methods": enabled_payment_methods,
                "google_oauth_enabled": google_oauth_enabled,
                "meta_oauth_enabled": meta_oauth_enabled,
                "social_dock": social_dock,
                "flat_delivery_fee": str(settings_row.flat_delivery_fee),
                "announcement": settings_row.announcement,
                "commerce_cta": {
                    "label": settings_row.commerce_cta_label,
                    "url": settings_row.commerce_cta_url,
                },
                "section_visibility": visibility,
                "section_order": order,
                "landing_customizable": package_landing_customizable(tenant),
            }
        )


class StorefrontHomeView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_public"

    def get(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        return success_response(data=catalog_home_payload())


class StorefrontCatalogView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_public"

    def get(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        qs = published_products()
        category = request.query_params.get("category")
        if category:
            qs = qs.filter(Q(category_id=category) | Q(category__slug=category))
        brand = request.query_params.get("brand")
        if brand:
            qs = qs.filter(Q(brand_id=brand) | Q(brand__name__iexact=brand))
        min_price = request.query_params.get("min_price")
        if min_price:
            qs = qs.filter(price__gte=min_price)
        max_price = request.query_params.get("max_price")
        if max_price:
            qs = qs.filter(price__lte=max_price)
        featured = request.query_params.get("featured")
        if featured in {"1", "true"}:
            qs = qs.filter(storefront_featured=True)
        search = (request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(sku__icontains=search)
                | Q(description__icontains=search)
            )
        ordering = (request.query_params.get("ordering") or "").strip()
        order_map = {
            "price": ("price", "-pk"),
            "-price": ("-price", "-pk"),
            "name": ("name", "-pk"),
            "-name": ("-name", "-pk"),
            "newest": ("-created_at", "-pk"),
        }
        qs = qs.order_by(*order_map.get(ordering, ("-created_at", "-pk")))
        from shared.pagination import CursorPagination

        from decimal import Decimal
        from apps.ecommerce.services.catalog import bulk_branch_stock_map

        paginator = CursorPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        items = list(page) if page is not None else list(qs[:60])
        stock_map = bulk_branch_stock_map(items)
        pagination = paginator.get_pagination_metadata() if page is not None else None
        return list_success_response(
            items=[
                serialize_product(p, stock_qty=stock_map.get(p.id, Decimal("0")))
                for p in items
            ],
            pagination=pagination,
        )


class StorefrontProductView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_public"

    def get(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        product_id = request.query_params.get("id")
        slug = request.query_params.get("slug")
        if not product_id and not slug:
            return error_response(
                message="Product id or slug is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        if product_id:
            product = published_products().filter(pk=product_id).first()
        else:
            product = published_products().filter(slug=slug).first()
        if product is None:
            return error_response(
                message="Product not found.",
                error_code=str(ErrorCode.PRODUCT_NOT_FOUND),
                http_status=404,
            )
        reviews = ProductReview.objects.filter(
            product=product, status=ProductReview.STATUS_APPROVED
        )[:8]
        related_qs = (
            published_products()
            .filter(category_id=product.category_id)
            .exclude(pk=product.pk)[:4]
        )
        data = serialize_product(product)
        data["reviews"] = [
            {
                "id": str(r.id),
                "rating": r.rating,
                "title": r.title,
                "body": r.body,
                "verified": r.is_verified_purchase,
            }
            for r in reviews
        ]
        data["related_products"] = [
            serialize_product(rel, include_variants=False) for rel in related_qs
        ]
        return success_response(data=data)


class StorefrontCategoryView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_public"

    def get(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        cats = Category.objects.filter(is_active=True).order_by("name")
        return success_response(data={"items": [serialize_category(c) for c in cats]})


def _attach_cart_cookie(response, new_cookie):
    if new_cookie:
        set_cart_cookie(response, new_cookie)
    return response


def _with_cart_token(data, new_cookie):
    if new_cookie:
        return {**data, "cart_token": new_cookie}
    return data


class StorefrontCartView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_cart"
    authentication_classes = []

    def _cart(self, request):

        account = get_account_from_request(request)
        return get_or_create_cart(
            account=account, cart_cookie=get_cart_token_from_request(request)
        )

    def get(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        cart, new_cookie = self._cart(request)
        settings_row = get_storefront_settings()
        branch = settings_row.default_branch
        quote = {"lines": [], "grand_total": "0"}
        if branch is not None:
            from apps.ecommerce.services.checkout import quote_cart as build_quote

            quote = build_quote(cart, branch=branch)
        response = success_response(
            data=_with_cart_token(
                {"cart_id": str(cart.id), "item_count": cart.items.count(), **quote},
                new_cookie,
            )
        )
        return _attach_cart_cookie(response, new_cookie)

    def post(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        serializer = CartItemWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = Product.objects.filter(pk=serializer.validated_data["product_id"]).first()
        if product is None:
            return error_response(
                message="Product not found.",
                error_code=str(ErrorCode.PRODUCT_NOT_FOUND),
                http_status=404,
            )
        variant = None
        package = None
        if serializer.validated_data.get("variant_id"):
            variant = ProductVariant.objects.filter(
                pk=serializer.validated_data["variant_id"],
                product=product,
                is_active=True,
            ).first()
            if variant is None:
                return error_response(
                    message="Variant not found for this product.",
                    error_code=str(ErrorCode.VALIDATION_ERROR),
                    http_status=400,
                )
        if serializer.validated_data.get("package_id"):
            package = ProductPackage.objects.filter(
                pk=serializer.validated_data["package_id"],
                product=product,
                is_active=True,
            ).first()
            if package is None:
                return error_response(
                    message="Package not found for this product.",
                    error_code=str(ErrorCode.VALIDATION_ERROR),
                    http_status=400,
                )
        cart, new_cookie = self._cart(request)
        add_item(
            cart,
            product=product,
            quantity=serializer.validated_data["quantity"],
            variant=variant,
            package=package,
        )
        response = success_response(
            data=_with_cart_token(
                {"cart_id": str(cart.id), "item_count": cart.items.count()},
                new_cookie,
            )
        )
        return _attach_cart_cookie(response, new_cookie)

    def patch(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        serializer = CartItemWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = Product.objects.filter(
            pk=serializer.validated_data["product_id"]
        ).first()
        if product is None:
            return error_response(
                message="Product not found.",
                error_code=str(ErrorCode.PRODUCT_NOT_FOUND),
                http_status=404,
            )
        variant = None
        if serializer.validated_data.get("variant_id"):
            variant = ProductVariant.objects.filter(
                pk=serializer.validated_data["variant_id"],
                product=product,
                is_active=True,
            ).first()
            if variant is None:
                return error_response(
                    message="Variant not found for this product.",
                    error_code=str(ErrorCode.VALIDATION_ERROR),
                    http_status=400,
                )
        package = None
        if serializer.validated_data.get("package_id"):
            package = ProductPackage.objects.filter(
                pk=serializer.validated_data["package_id"],
                product=product,
                is_active=True,
            ).first()
            if package is None:
                return error_response(
                    message="Package not found for this product.",
                    error_code=str(ErrorCode.VALIDATION_ERROR),
                    http_status=400,
                )
        cart, new_cookie = self._cart(request)
        update_item_quantity(
            cart,
            product=product,
            quantity=serializer.validated_data["quantity"],
            variant=variant,
            package=package,
        )
        settings_row = get_storefront_settings()
        quote = (
            quote_cart(cart, branch=settings_row.default_branch)
            if settings_row.default_branch
            else {"lines": [], "grand_total": "0"}
        )
        response = success_response(
            data=_with_cart_token(
                {"cart_id": str(cart.id), "item_count": cart.items.count(), **quote},
                new_cookie,
            ),
            message="Cart updated.",
        )
        return _attach_cart_cookie(response, new_cookie)

    def delete(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        cart, new_cookie = self._cart(request)
        item_id = request.query_params.get("item_id") or (
            request.data.get("item_id") if isinstance(request.data, dict) else None
        )
        product_id = request.query_params.get("product_id") or (
            request.data.get("product_id") if isinstance(request.data, dict) else None
        )
        variant_id = request.query_params.get("variant_id") or (
            request.data.get("variant_id") if isinstance(request.data, dict) else None
        )
        if item_id or product_id:
            remove_item(
                cart, item_id=item_id, product_id=product_id, variant_id=variant_id
            )
        else:
            clear_cart(cart)
        settings_row = get_storefront_settings()
        quote = (
            quote_cart(cart, branch=settings_row.default_branch)
            if settings_row.default_branch
            else {"lines": [], "grand_total": "0"}
        )
        response = success_response(
            data=_with_cart_token(
                {"cart_id": str(cart.id), "item_count": cart.items.count(), **quote},
                new_cookie,
            ),
            message="Cart updated.",
        )
        return _attach_cart_cookie(response, new_cookie)


class StorefrontCheckoutView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_checkout"

    def post(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        settings_row = get_storefront_settings()
        branch = settings_row.default_branch
        if branch is None:
            from apps.branch.models import Branch

            branch = Branch.objects.order_by("created_at").first()
        if branch is None:
            return error_response(
                message="No fulfillment branch is configured.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        account = get_account_from_request(request)
        if account is None and not settings_row.guest_checkout_enabled:
            return error_response(
                message="Sign in to checkout.",
                error_code=str(ErrorCode.AUTHENTICATION_REQUIRED),
                http_status=401,
            )
        cart, new_cookie = get_or_create_cart(
            account=account, cart_cookie=get_cart_token_from_request(request)
        )
        from shared.observability.metrics import record_storefront_order

        try:
            order, guest_token = place_order(
                cart=cart,
                branch=branch,
                payment_method=data["payment_method"],
                email=data["email"],
                phone=data.get("phone") or "",
                shipping=data.get("shipping") or {},
                idempotency_key=data["idempotency_key"],
                account=account,
                coupon_code=data.get("coupon_code") or "",
                shipping_method_id=data.get("shipping_method_id"),
                tenant=request.tenant,
                bkash_sender_number=data.get("bkash_sender_number") or "",
                bkash_trx_id=data.get("bkash_trx_id") or "",
            )
        except Exception:
            record_storefront_order(outcome="failure")
            raise
        record_storefront_order(outcome="success")
        payload = {
            "order_id": str(order.id),
            "order_number": order.order_number,
            "status": order.status,
            "grand_total": str(order.grand_total),
            "guest_token": guest_token,
            "tracking_path": order_tracking_path(order) if guest_token or (account and order.account_id == account.id) else "",
            "gateway_url": "",
        }
        if order.payment_method == "sslcommerz" and order.status == "pending_payment":
            initiated = initiate_sslcommerz(
                request=request, order=order, tenant=request.tenant
            )
            payload["gateway_url"] = initiated["gateway_url"]
            payload["tran_id"] = initiated["tran_id"]
        elif order.payment_method == "bkash_merchant" and order.status == "pending_payment":
            initiated = initiate_bkash_merchant(
                request=request, order=order, tenant=request.tenant
            )
            payload["gateway_url"] = initiated["gateway_url"]
            payload["tran_id"] = initiated["tran_id"]
            payload["payment_id"] = initiated.get("payment_id", "")
        elif order.payment_method == "stripe" and order.status == "pending_payment":
            initiated = initiate_stripe(
                request=request, order=order, tenant=request.tenant
            )
            payload["gateway_url"] = initiated["gateway_url"]
            payload["tran_id"] = initiated["tran_id"]
            payload["session_id"] = initiated.get("session_id", "")
        response = success_response(
            data=_with_cart_token(payload, new_cookie), message="Order placed."
        )
        return _attach_cart_cookie(response, new_cookie)


class StorefrontAuthRegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_auth"

    def post(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        settings_row = get_storefront_settings()
        if not settings_row.accounts_enabled:
            return error_response(
                message="Customer accounts are disabled for this storefront.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=403,
            )
        email = (request.data.get("email") or "").strip()
        password = request.data.get("password") or ""
        name = request.data.get("name") or ""
        phone = request.data.get("phone") or ""
        if not email or not password:
            return error_response(
                message="Email and password are required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        if len(password) < 8:
            return error_response(
                message="Password must be at least 8 characters.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        try:
            account = register_customer(
                email=email, password=password, name=name, phone=phone
            )
        except ValueError as exc:
            return error_response(
                message=str(exc), error_code=str(ErrorCode.DUPLICATE_RESOURCE), http_status=400
            )
        guest_cookie = get_cart_token_from_request(request)
        if guest_cookie:
            guest_cart, created_cookie = get_or_create_cart(
                account=None, cart_cookie=guest_cookie
            )
            if created_cookie is None and guest_cart.items.exists():
                merge_guest_cart_into_account(guest_cart, account)
        raw = create_customer_session(account, request)
        response = success_response(data={"email": account.email}, message="Account created.")
        set_customer_session_cookie(response, raw, max_age=14 * 24 * 3600)
        return response


class StorefrontAuthLoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_auth"

    def post(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        settings_row = get_storefront_settings()
        if not settings_row.accounts_enabled:
            return error_response(
                message="Customer accounts are disabled for this storefront.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=403,
            )
        try:
            account = authenticate_customer(
                email=request.data.get("email") or "",
                password=request.data.get("password") or "",
            )
        except ValueError as exc:
            from shared.observability.metrics import record_login_failure

            record_login_failure(portal="storefront")
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.INVALID_CREDENTIALS),
                http_status=400,
            )
        guest_cookie = get_cart_token_from_request(request)
        if guest_cookie:
            guest_cart, created_cookie = get_or_create_cart(
                account=None, cart_cookie=guest_cookie
            )
            if created_cookie is None and guest_cart.items.exists():
                merge_guest_cart_into_account(guest_cart, account)
        raw = create_customer_session(account, request)
        response = success_response(data={"email": account.email}, message="Signed in.")
        set_customer_session_cookie(response, raw, max_age=14 * 24 * 3600)
        return response


class StorefrontAuthLogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        from apps.ecommerce.auth import CUSTOMER_SESSION_COOKIE, hash_token
        from apps.ecommerce.models import CustomerSession

        raw_token = (
            request.COOKIES.get(CUSTOMER_SESSION_COOKIE)
            or request.META.get("HTTP_X_STORE_SESSION")
            or ""
        ).strip()
        if raw_token:
            CustomerSession.objects.filter(token_hash=hash_token(raw_token)).delete()
        response = success_response(data={}, message="Signed out.")
        clear_customer_session_cookie(response)
        return response


class StorefrontMeView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        account = get_account_from_request(request)
        if account is None:
            return error_response(
                message="Not signed in.",
                error_code=str(ErrorCode.AUTHENTICATION_REQUIRED),
                http_status=401,
            )
        return success_response(
            data={
                "email": account.email,
                "name": account.customer.name,
                "phone": account.customer.phone,
            }
        )

    def patch(self, request):
        account = get_account_from_request(request)
        if account is None:
            return error_response(
                message="Not signed in.",
                error_code=str(ErrorCode.AUTHENTICATION_REQUIRED),
                http_status=401,
            )
        customer = account.customer
        update_fields = []
        if "name" in request.data:
            customer.name = str(request.data.get("name") or "").strip()[:255]
            update_fields.append("name")
        if "phone" in request.data:
            customer.phone = str(request.data.get("phone") or "").strip()[:30]
            update_fields.append("phone")
        if update_fields:
            update_fields.append("updated_at")
            customer.save(update_fields=update_fields)
        return success_response(
            data={
                "email": account.email,
                "name": customer.name,
                "phone": customer.phone,
            },
            message="Profile updated.",
        )


class StorefrontOrdersView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        from apps.ecommerce.models import EcommerceOrder

        account = get_account_from_request(request)
        if account is None:
            return error_response(
                message="Not signed in.",
                error_code=str(ErrorCode.AUTHENTICATION_REQUIRED),
                http_status=401,
            )
        orders = EcommerceOrder.objects.filter(account=account).order_by("-created_at")[:50]
        return success_response(
            data={
                "items": [
                    {
                        "id": str(o.id),
                        "order_number": o.order_number,
                        "status": o.status,
                        "grand_total": str(o.grand_total),
                        "created_at": o.created_at.isoformat(),
                        "currency": o.currency,
                        "payment_method": o.payment_method,
                    }
                    for o in orders
                ]
            }
        )


class StorefrontWishlistView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_cart"

    def get(self, request):
        account = get_account_from_request(request)
        if account is None:
            return error_response(
                message="Not signed in.",
                error_code=str(ErrorCode.AUTHENTICATION_REQUIRED),
                http_status=401,
            )
        from decimal import Decimal
        from apps.ecommerce.services.catalog import bulk_branch_stock_map

        wishlist, _ = Wishlist.objects.get_or_create(account=account, defaults={"is_published": True})
        items = list(
            wishlist.items.filter(product__is_active=True, product__is_published=True)
            .select_related("product__category")
            .order_by("-created_at")[:100]
        )
        stock_map = bulk_branch_stock_map([i.product for i in items])
        return success_response(
            data={
                "items": [
                    {
                        "id": str(i.id),
                        "product": serialize_product(
                            i.product,
                            include_variants=False,
                            stock_qty=stock_map.get(i.product_id, Decimal("0")),
                        ),
                    }
                    for i in items
                ]
            }
        )

    def post(self, request):
        account = get_account_from_request(request)
        if account is None:
            return error_response(
                message="Not signed in.",
                error_code=str(ErrorCode.AUTHENTICATION_REQUIRED),
                http_status=401,
            )
        product = published_products().filter(pk=request.data.get("product_id")).first()
        if product is None:
            return error_response(
                message="Product not found.",
                error_code=str(ErrorCode.PRODUCT_NOT_FOUND),
                http_status=404,
            )
        wishlist, _ = Wishlist.objects.get_or_create(account=account, defaults={"is_published": True})
        WishlistItem.objects.get_or_create(
            wishlist=wishlist, product=product, defaults={"is_published": True}
        )
        return success_response(data={}, message="Saved to wishlist.")

    def delete(self, request):
        account = get_account_from_request(request)
        if account is None:
            return error_response(
                message="Not signed in.",
                error_code=str(ErrorCode.AUTHENTICATION_REQUIRED),
                http_status=401,
            )
        wishlist = Wishlist.objects.filter(account=account).first()
        if wishlist is None:
            return success_response(data={}, message="Removed from wishlist.")
        product_id = request.query_params.get("product_id") or (
            request.data.get("product_id") if isinstance(request.data, dict) else None
        )
        item_id = request.query_params.get("id") or (
            request.data.get("id") if isinstance(request.data, dict) else None
        )
        qs = wishlist.items.all()
        if item_id:
            qs = qs.filter(pk=item_id)
        elif product_id:
            qs = qs.filter(product_id=product_id)
        qs.delete()
        return success_response(data={}, message="Removed from wishlist.")


class StorefrontReviewView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_auth"

    def post(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        if not get_storefront_settings().reviews_enabled:
            return error_response(
                message="Product reviews are disabled for this storefront.",
                error_code=str(ErrorCode.PERMISSION_DENIED),
                http_status=403,
            )
        account = get_account_from_request(request)
        if account is None:
            return error_response(
                message="Not signed in.",
                error_code=str(ErrorCode.AUTHENTICATION_REQUIRED),
                http_status=401,
            )
        serializer = ReviewWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        product = published_products().filter(pk=data["product_id"]).first()
        if product is None:
            return error_response(
                message="Product not found.",
                error_code=str(ErrorCode.PRODUCT_NOT_FOUND),
                http_status=404,
            )
        from apps.ecommerce.models import EcommerceOrder

        verified = EcommerceOrder.objects.filter(
            account=account,
            status__in=[
                EcommerceOrder.STATUS_CONFIRMED,
                EcommerceOrder.STATUS_FULFILLING,
                EcommerceOrder.STATUS_FULFILLED,
            ],
            lines__product=product,
        ).exists()
        review, _ = ProductReview.objects.update_or_create(
            product=product,
            account=account,
            defaults={
                "rating": data["rating"],
                "title": data.get("title") or "",
                "body": data.get("body") or "",
                "is_verified_purchase": verified,
                "status": ProductReview.STATUS_PENDING,
                "is_published": True,
            },
        )
        return success_response(
            data={"id": str(review.id), "verified": verified},
            message="Review submitted.",
        )


class StorefrontOrderLookupView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_public"

    def get(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        import hmac

        from apps.ecommerce.models import EcommerceOrder

        order_id = request.query_params.get("id")
        token = request.query_params.get("token") or ""
        if not order_id:
            return error_response(
                message="Order id is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        from rest_framework import serializers
        from apps.ecommerce.serializers import StorefrontOrderSerializer

        order_id = serializers.UUIDField().run_validation(order_id)
        order = EcommerceOrder.objects.prefetch_related("lines", "events").filter(pk=order_id).first()
        if order is None:
            return error_response(
                message="Order not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=404,
            )
        account = get_account_from_request(request)
        allowed = bool(account and order.account_id == account.id) or has_order_tracking_token(order, token)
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
        return success_response(data=StorefrontOrderSerializer(order).data)
