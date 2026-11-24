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
from apps.ecommerce.services.cart import add_item, get_or_create_cart
from apps.ecommerce.services.catalog import (
    catalog_home_payload,
    published_products,
    serialize_category,
    serialize_product,
)
from apps.ecommerce.services.checkout import place_order, quote_cart
from apps.ecommerce.services.payments import initiate_sslcommerz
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
        return success_response(
            data={
                "name": tenant.name,
                "slug": tenant.slug,
                "primary_color": getattr(tenant, "primary_color", "") or "",
                "secondary_color": getattr(tenant, "secondary_color", "") or "",
                "guest_checkout_enabled": settings_row.guest_checkout_enabled,
                "accounts_enabled": settings_row.accounts_enabled,
                "reviews_enabled": settings_row.reviews_enabled,
                "cod_enabled": settings_row.cod_enabled,
                "sslcommerz_enabled": settings_row.sslcommerz_enabled,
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
        items = list(qs[:60])
        return list_success_response(items=[serialize_product(p) for p in items])


class StorefrontProductView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_public"

    def get(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
        product_id = request.query_params.get("id")
        if not product_id:
            return error_response(
                message="Product id is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        product = published_products().filter(pk=product_id).first()
        if product is None:
            return error_response(
                message="Product not found.",
                error_code=str(ErrorCode.PRODUCT_NOT_FOUND),
                http_status=404,
            )
        reviews = ProductReview.objects.filter(
            product=product, status=ProductReview.STATUS_APPROVED
        )[:8]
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
        from apps.ecommerce.auth import StorefrontCustomerAuthentication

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
                pk=serializer.validated_data["variant_id"]
            ).first()
        if serializer.validated_data.get("package_id"):
            package = ProductPackage.objects.filter(
                pk=serializer.validated_data["package_id"]
            ).first()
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
        order, guest_token = place_order(
            cart=cart,
            branch=branch,
            payment_method=data["payment_method"],
            email=data["email"],
            phone=data.get("phone") or "",
            shipping=data.get("shipping") or {},
            idempotency_key=data["idempotency_key"],
            account=account,
        )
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
        email = (request.data.get("email") or "").strip()
        password = request.data.get("password") or ""
        name = request.data.get("name") or ""
        if not email or not password:
            return error_response(
                message="Email and password are required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=400,
            )
        try:
            account = register_customer(email=email, password=password, name=name)
        except ValueError as exc:
            return error_response(
                message=str(exc), error_code=str(ErrorCode.DUPLICATE_RESOURCE), http_status=400
            )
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
        try:
            account = authenticate_customer(
                email=request.data.get("email") or "",
                password=request.data.get("password") or "",
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.INVALID_CREDENTIALS),
                http_status=400,
            )
        raw = create_customer_session(account, request)
        response = success_response(data={"email": account.email}, message="Signed in.")
        set_customer_session_cookie(response, raw, max_age=14 * 24 * 3600)
        return response


class StorefrontAuthLogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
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
        wishlist, _ = Wishlist.objects.get_or_create(account=account, defaults={"is_published": True})
        items = wishlist.items.select_related("product")
        return success_response(
            data={
                "items": [
                    {
                        "id": str(i.id),
                        "product": serialize_product(i.product, include_variants=False),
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
        product = Product.objects.filter(pk=request.data.get("product_id")).first()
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


class StorefrontReviewView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "storefront_auth"

    def post(self, request):
        blocked = _guard_storefront(request)
        if blocked:
            return blocked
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
        product = Product.objects.filter(pk=data["product_id"]).first()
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
