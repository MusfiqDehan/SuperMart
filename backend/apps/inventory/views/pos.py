"""POS checkout and order views."""

from uuid import UUID

from django.db.models import Exists, OuterRef, Q
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.permissions import HasFeaturePermission
from apps.branch.models import Branch
from apps.configuration.services.pos_receipt import ReceiptService
from apps.inventory.models import (
    Customer,
    LoyaltyAccount,
    PaymentMethod,
    POSBranchConfig,
    POSConfig,
    Product,
    ProductPackage,
    ProductVariant,
    Sale,
    StockLevel,
)
from apps.inventory.openapi import (
    POS_TENANT_TAG,
    document_crud_view,
    document_inventory_get_api_view,
    document_inventory_post_api_view,
    inventory_get_responses,
    inventory_post_responses,
)
from apps.configuration.openapi_schemas import POSCheckoutWithReceiptResponseSerializer
from apps.inventory.openapi_schemas import (
    POSCartValidateRequestSerializer,
    POSCartValidateResponseSerializer,
    POSCategoryCountsResponseSerializer,
    POSCheckoutRequestSerializer,
    POSProductRowSerializer,
)
from apps.inventory.serializers.payment import (
    PaymentMethodSerializer,
    POSBranchConfigSerializer,
    POSConfigSerializer,
    POSCustomerSerializer,
)
from apps.inventory.serializers.promotions import SaleListSerializer, SaleSerializer
from shared.pagination import CursorPagination
from shared.db.time_bounds import parse_date_range_bounds
from apps.inventory.services.checkout import CheckoutService
from apps.inventory.services.barcode import ScanResolutionService
from apps.inventory.services.pos_catalog import (
    branch_base_stock_by_product,
    pos_category_product_counts,
    pos_row_from_match,
    sellable_product_q,
    is_product_sellable,
)
from shared.responses import error_response, success_response
from shared.responses.error_codes import ErrorCode
from shared.responses.exceptions import DomainAPIException
from shared.tenancy.helpers import (
    assert_user_branch_access,
    get_user_branch_scope_ids,
    is_tenant_admin_user,
    scope_queryset_by_branch_access,
)
from shared.views import ModelCRUDView


def _branch_access_response(user, branch_id):
    try:
        assert_user_branch_access(user, branch_id)
    except DomainAPIException as exc:
        return error_response(
            message=exc.user_message,
            error_code=exc.error_code,
            http_status=exc.status_code,
        )
    return None


def _format_decimal(value) -> str:
    """Render a Decimal/number as a clean string without trailing zeros."""
    if value is None:
        return "0"
    text = str(value)
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


#: Default page size for the POS product grid.
MAX_POS_PRODUCT_ROWS = 50


class POSProductCursorPagination(CursorPagination):
    ordering = ("name", "pk")
    page_size = MAX_POS_PRODUCT_ROWS
    max_page_size = 100


@document_inventory_get_api_view(
    tags=[POS_TENANT_TAG],
    summary="List sellable POS products",
    description=(
        "Returns branch-scoped product catalog with live stock quantities. "
        "Requires pos view permission. Query param branch is required. "
        "Branch-assigned users may only query their assigned branch."
    ),
    response_serializer=POSProductRowSerializer,
    many=True,
)
class POSProductListView(APIView):
    permission_classes = [HasFeaturePermission.require("pos", "view")]

    def get(self, request: Request) -> Response:
        branch_id = request.query_params.get("branch")
        if not branch_id:
            return error_response(
                message="branch query param is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        denied = _branch_access_response(request.user, branch_id)
        if denied is not None:
            return denied

        products = (
            Product.objects.filter(sellable_product_q())
            .select_related("category", "unit")
            .order_by("name")
        )

        search = request.query_params.get("search", "").strip()
        if search:
            products = products.filter(
                Q(name__icontains=search)
                | Q(sku__icontains=search)
                | Q(barcode__icontains=search)
            )

        barcode = request.query_params.get("barcode", "").strip()
        if barcode:
            try:
                match = ScanResolutionService.resolve(barcode)
            except DomainAPIException as exc:
                return error_response(
                    message=exc.user_message,
                    error_code=str(exc.error_code),
                    http_status=exc.status_code,
                )
            row = pos_row_from_match(match=match, branch_id=UUID(branch_id))
            if not is_product_sellable(match.product):
                return error_response(
                    message="This product is expired or inactive and cannot be sold.",
                    error_code=str(ErrorCode.VALIDATION_ERROR),
                    http_status=status.HTTP_400_BAD_REQUEST,
                )
            return success_response(data=[row], message="POS products retrieved.")

        category = request.query_params.get("category", "").strip()
        if category:
            products = products.filter(category_id=category)

        selling_type = request.query_params.get("selling_type", "").strip()
        if selling_type:
            products = products.filter(selling_type=selling_type)

        updated_since = request.query_params.get("updated_since", "").strip()
        if updated_since:
            from django.utils.dateparse import parse_datetime

            parsed_since = parse_datetime(updated_since)
            if parsed_since is not None:
                products = products.filter(updated_at__gte=parsed_since)

        ids_param = request.query_params.get("ids", "").strip()
        ordered_ids: list[str] = []
        if ids_param:
            seen: set[str] = set()
            for raw in ids_param.split(","):
                value = raw.strip()
                if value and value not in seen:
                    seen.add(value)
                    ordered_ids.append(value)
            products = products.filter(id__in=ordered_ids)

        in_stock_only = request.query_params.get("in_stock", "").strip().lower() in (
            "1",
            "true",
            "yes",
            "on",
        )

        if in_stock_only:
            products = products.annotate(
                has_stock=Exists(
                    StockLevel.objects.filter(
                        product_id=OuterRef("pk"),
                        branch_id=branch_id,
                        quantity__gt=0,
                    )
                )
            ).filter(has_stock=True)

        paginator = POSProductCursorPagination()
        page = paginator.paginate_queryset(products, request, view=self)
        if page is None:
            page = list(products[:MAX_POS_PRODUCT_ROWS])

        stock_by_product = branch_base_stock_by_product(
            branch_id=UUID(branch_id),
            product_ids=[product.id for product in page],
        )

        if ordered_ids:
            products_by_id = {str(product.id): product for product in page}
            ordered_products = [
                products_by_id[pid] for pid in ordered_ids if pid in products_by_id
            ]
        else:
            ordered_products = list(page)

        rows = []
        for product in ordered_products:
            stock_qty = stock_by_product.get(product.id) or 0
            images = product.images or []
            rows.append(
                {
                    "id": str(product.id),
                    "name": product.name,
                    "sku": product.sku,
                    "barcode": product.barcode or "",
                    "price": _format_decimal(product.price),
                    "available_stock": _format_decimal(stock_qty),
                    "category_id": (
                        str(product.category_id) if product.category_id else None
                    ),
                    "category_name": (
                        product.category.name if product.category_id else ""
                    ),
                    "image": images[0] if images else "",
                    "tax_type": product.tax_type,
                    "unit_name": product.unit.name if product.unit_id else "",
                    "selling_type": product.selling_type,
                    "entity_type": "product",
                    "variant_id": None,
                    "package_id": None,
                    "unit_quantity": 1,
                }
            )
        return paginator.get_paginated_response(
            rows, message="POS products retrieved."
        )


@document_inventory_get_api_view(
    tags=[POS_TENANT_TAG],
    summary="POS product counts by category",
    description=(
        "Returns active product totals for POS category tabs: overall count and "
        "per-category counts for the tenant catalog. Requires pos view permission "
        "and branch query param for branch access checks. Supports the same "
        "selling_type and in_stock filters as the POS product list."
    ),
    response_serializer=POSCategoryCountsResponseSerializer,
)
class POSProductCategoryCountsView(APIView):
    permission_classes = [HasFeaturePermission.require("pos", "view")]

    def get(self, request: Request) -> Response:
        branch_id = request.query_params.get("branch")
        if not branch_id:
            return error_response(
                message="branch query param is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        denied = _branch_access_response(request.user, branch_id)
        if denied is not None:
            return denied

        selling_type = request.query_params.get("selling_type", "").strip()
        in_stock_only = request.query_params.get("in_stock", "").strip().lower() in (
            "1",
            "true",
            "yes",
            "on",
        )
        data = pos_category_product_counts(
            branch_id=UUID(branch_id),
            selling_type=selling_type,
            in_stock_only=in_stock_only,
        )
        return success_response(data=data, message="POS category counts retrieved.")


@document_inventory_get_api_view(
    tags=[POS_TENANT_TAG],
    summary="Scan product by barcode",
    description=(
        "Unified POS scan resolving product, variant, or package barcode. "
        "Returns a checkout-ready row with entity_type, variant_id, package_id, "
        "and branch stock. Requires pos view permission and branch query param."
    ),
    response_serializer=POSProductRowSerializer,
    include_not_found=True,
)
class POSProductScanView(APIView):
    permission_classes = [HasFeaturePermission.require("pos", "view")]

    def get(self, request: Request) -> Response:
        branch_id = request.query_params.get("branch")
        code = request.query_params.get("code", "").strip()
        if not branch_id:
            return error_response(
                message="branch query param is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        if not code:
            return error_response(
                message="code query param is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        denied = _branch_access_response(request.user, branch_id)
        if denied is not None:
            return denied
        try:
            match = ScanResolutionService.resolve(code)
        except DomainAPIException as exc:
            return error_response(
                message=exc.user_message,
                error_code=str(exc.error_code),
                http_status=exc.status_code,
            )
        if not is_product_sellable(match.product):
            return error_response(
                message="This product is expired or inactive and cannot be sold.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        row = pos_row_from_match(match=match, branch_id=UUID(branch_id))
        return success_response(data=row, message="Scan resolved.")


@document_inventory_post_api_view(
    tags=[POS_TENANT_TAG],
    summary="Validate POS cart",
    description=(
        "Validates line items, stock, and promotion preview for checkout. "
        "Branch-assigned users may only validate carts for their branch."
    ),
    request_serializer=POSCartValidateRequestSerializer,
    response_serializer=POSCartValidateResponseSerializer,
)
class POSCartValidateView(APIView):
    permission_classes = [HasFeaturePermission.require("pos", "view")]

    def post(self, request):
        branch_id = request.data.get("branch")
        denied = _branch_access_response(request.user, branch_id)
        if denied is not None:
            return denied
        branch = Branch.objects.filter(pk=branch_id).first()
        if branch is None:
            return error_response(
                message="Branch not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        raw_lines = request.data.get("lines", [])
        # Batch-fetch all referenced products/variants/packages in 3 queries
        # instead of one lookup per cart line (mirrors the checkout path).
        product_ids = [entry.get("product") for entry in raw_lines if entry.get("product")]
        variant_ids = [entry.get("variant") for entry in raw_lines if entry.get("variant")]
        package_ids = [entry.get("package") for entry in raw_lines if entry.get("package")]
        products = {
            str(item.id): item for item in Product.objects.filter(pk__in=product_ids)
        }
        variants = {
            str(item.id): item
            for item in ProductVariant.objects.filter(pk__in=variant_ids)
        }
        packages = {
            str(item.id): item
            for item in ProductPackage.objects.filter(pk__in=package_ids)
        }
        lines = []
        for entry in raw_lines:
            product = products.get(str(entry.get("product")))
            if product is None:
                return error_response(
                    message="Product not found.",
                    error_code=str(ErrorCode.NOT_FOUND),
                    http_status=status.HTTP_404_NOT_FOUND,
                )
            variant = variants.get(str(entry["variant"])) if entry.get("variant") else None
            package = packages.get(str(entry["package"])) if entry.get("package") else None
            lines.append(
                {
                    "product": product,
                    "variant": variant,
                    "package": package,
                    "quantity": entry.get("quantity", 1),
                    "unit_price": entry.get("unit_price", product.price),
                }
            )
        result = CheckoutService.validate_cart(
            branch=branch,
            lines=lines,
            coupon_code=request.data.get("coupon_code"),
            voucher_code=request.data.get("voucher_code"),
        )
        return success_response(data=result, message="Cart validated.")


@document_inventory_post_api_view(
    tags=[POS_TENANT_TAG],
    summary="Complete POS checkout",
    description=(
        "Atomically creates sale, payments, discounts, and decrements branch stock. "
        "Supports idempotency_key for replay protection. Branch-assigned users "
        "may only checkout at their assigned branch. Response includes a receipt "
        "object built from the effective branch receipt configuration."
    ),
    request_serializer=POSCheckoutRequestSerializer,
    response_serializer=POSCheckoutWithReceiptResponseSerializer,
    created=True,
)
class POSCheckoutView(APIView):
    permission_classes = [HasFeaturePermission.require("pos", "edit")]
    throttle_scope = "pos_checkout"

    def get_throttles(self):
        from rest_framework.throttling import ScopedRateThrottle

        from shared.api.throttling import BurstUserRateThrottle

        return [BurstUserRateThrottle(), ScopedRateThrottle()]

    def post(self, request):
        branch_id = request.data.get("branch")
        denied = _branch_access_response(request.user, branch_id)
        if denied is not None:
            return denied
        if not request.data.get("idempotency_key"):
            return error_response(
                message="idempotency_key is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        branch = Branch.objects.filter(pk=branch_id).first()
        if branch is None:
            return error_response(
                message="Branch not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=status.HTTP_404_NOT_FOUND,
            )
        customer = None
        if request.data.get("customer"):
            customer_qs = Customer.objects.filter(pk=request.data["customer"])
            customer = scope_queryset_by_branch_access(
                customer_qs, request.user, branch_field="branch_id"
            ).first()
            if customer is None:
                return error_response(
                    message="Customer not found.",
                    error_code=str(ErrorCode.NOT_FOUND),
                    http_status=status.HTTP_404_NOT_FOUND,
                )
        raw_lines = request.data.get("lines", [])
        if not isinstance(raw_lines, list) or not raw_lines:
            return error_response(
                message="At least one sale line is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        product_ids = [entry.get("product") for entry in raw_lines if isinstance(entry, dict) and entry.get("product")]
        variant_ids = [entry.get("variant") for entry in raw_lines if isinstance(entry, dict) and entry.get("variant")]
        package_ids = [entry.get("package") for entry in raw_lines if isinstance(entry, dict) and entry.get("package")]
        products = {
            str(item.id): item for item in Product.objects.filter(pk__in=product_ids)
        }
        variants = {
            str(item.id): item
            for item in ProductVariant.objects.filter(pk__in=variant_ids, is_active=True)
        }
        packages = {
            str(item.id): item
            for item in ProductPackage.objects.filter(pk__in=package_ids, is_active=True)
        }
        lines = []
        for entry in raw_lines:
            if not isinstance(entry, dict):
                return error_response(
                    message="Invalid sale line.",
                    error_code=str(ErrorCode.VALIDATION_ERROR),
                    http_status=status.HTTP_400_BAD_REQUEST,
                )
            product = products.get(str(entry.get("product")))
            if product is None:
                return error_response(
                    message="Product not found.",
                    error_code=str(ErrorCode.NOT_FOUND),
                    http_status=status.HTTP_404_NOT_FOUND,
                )
            variant = None
            if entry.get("variant"):
                variant = variants.get(str(entry["variant"]))
                if variant is None or variant.product_id != product.id:
                    return error_response(
                        message="Variant does not belong to the specified product.",
                        error_code=str(ErrorCode.VALIDATION_ERROR),
                        http_status=status.HTTP_400_BAD_REQUEST,
                    )
            package = None
            if entry.get("package"):
                package = packages.get(str(entry["package"]))
                if package is None or package.product_id != product.id:
                    return error_response(
                        message="Package does not belong to the specified product.",
                        error_code=str(ErrorCode.VALIDATION_ERROR),
                        http_status=status.HTTP_400_BAD_REQUEST,
                    )
            # Authoritative catalog pricing: never accept arbitrary client unit_price overrides.
            lines.append(
                {
                    "product": product,
                    "variant": variant,
                    "package": package,
                    "quantity": entry.get("quantity", 1),
                }
            )
        payments = request.data.get("payments", [])
        if not isinstance(payments, list) or not payments:
            return error_response(
                message="At least one payment is required.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            loyalty_points = int(request.data.get("loyalty_points", 0) or 0)
        except (TypeError, ValueError):
            return error_response(
                message="loyalty_points must be a non-negative integer.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        if loyalty_points < 0:
            return error_response(
                message="loyalty_points cannot be negative.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        sale = CheckoutService.checkout(
            branch=branch,
            cashier=request.user,
            lines=lines,
            payments=payments,
            customer=customer,
            coupon_code=request.data.get("coupon_code"),
            voucher_code=request.data.get("voucher_code"),
            loyalty_points=loyalty_points,
            idempotency_key=request.data.get("idempotency_key"),
            notes=request.data.get("notes", ""),
        )
        data = SaleSerializer(sale).data
        bundle = ReceiptService.build_checkout_receipt_bundle(
            sale, render_preview=False
        )
        data.update(bundle)
        return success_response(
            data=data,
            message="Checkout completed.",
            http_status=status.HTTP_201_CREATED,
        )


class POSOrderCursorPagination(CursorPagination):
    ordering = ("-created_at", "-pk")


@document_crud_view(
    tags=[POS_TENANT_TAG],
    operations={
        "GET": {
            "summary": "List POS orders",
            "description": (
                "Lists POS sales with cursor pagination via `cursor` and "
                "`page_size`. Tenant admin sees all branches; branch-assigned "
                "users see their branch only. Optional ?branch= filters tenant "
                "admin results. Supports ?search= (ref_number or customer name), "
                "?status=pending|completed|cancelled, and ?from=/?to= date range "
                "(ISO dates) on created_at. Requires pos_orders view permission."
            ),
        },
    },
)
class POSOrderListView(ModelCRUDView):
    permission_classes = [HasFeaturePermission.require("pos_orders", "view")]
    queryset = (
        Sale.objects.select_related("branch", "customer", "cashier")
        .prefetch_related("lines", "payments", "discounts")
        .order_by("-created_at")
    )
    serializer_class = SaleListSerializer
    pagination_class = POSOrderCursorPagination
    filter_backends: list = []

    def get_success_message(self, action: str) -> str:
        if action == "list":
            return "POS orders retrieved successfully."
        return super().get_success_message(action)

    def get_queryset(self):
        qs = scope_queryset_by_branch_access(
            Sale.objects.select_related(
                "branch", "customer", "cashier"
            ).prefetch_related("lines", "payments", "discounts"),
            self.request.user,
            branch_field="branch_id",
            branch_filter_id=self.request.query_params.get("branch"),
        ).order_by("-created_at")

        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(ref_number__icontains=search) | Q(customer__name__icontains=search)
            )

        status_param = self.request.query_params.get("status", "").strip()
        if status_param:
            qs = qs.filter(status=status_param)

        from_param = self.request.query_params.get("from", "").strip()
        to_param = self.request.query_params.get("to", "").strip()
        start, end = parse_date_range_bounds(from_param or None, to_param or None)
        if start is not None:
            qs = qs.filter(created_at__gte=start)
        if end is not None:
            qs = qs.filter(created_at__lt=end)
        return qs

    def post(self, request, pk=None, **kwargs):
        return self.http_method_not_allowed(request)


@document_crud_view(
    tags=[POS_TENANT_TAG],
    operations={
        "GET": {
            "summary": "Retrieve POS order",
            "description": "Returns sale receipt detail.",
        },
        "POST": {
            "summary": "Cancel POS order",
            "description": (
                "POST with ?action=cancel restores stock. Branch-assigned users "
                "may only cancel orders in their branch scope."
            ),
        },
    },
)
class POSOrderDetailView(POSOrderListView):
    serializer_class = SaleSerializer

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [HasFeaturePermission.require("pos_orders", "view")()]
        return [HasFeaturePermission.require("pos_orders", "edit")()]

    def get_object(self):
        queryset = self.filter_queryset(self.get_queryset())
        obj = queryset.filter(pk=self.kwargs.get("pk")).first()
        if obj is None:
            raise DomainAPIException(
                error_code=ErrorCode.NOT_FOUND,
                user_message="Order not found.",
                status_code=404,
            )
        return obj

    actions = {
        "cancel": lambda v, r, pk: _cancel_order(v, r, pk),
    }


def _cancel_order(view, request, pk):
    qs = scope_queryset_by_branch_access(
        Sale.objects.all(),
        request.user,
        branch_field="branch_id",
        branch_filter_id=request.query_params.get("branch"),
    )
    sale = qs.filter(pk=pk).first()
    if sale is None:
        return error_response(
            message="Order not found.",
            error_code=str(ErrorCode.NOT_FOUND),
            http_status=status.HTTP_404_NOT_FOUND,
        )
    updated = CheckoutService.cancel_sale(sale, user=request.user)
    return success_response(
        data=SaleSerializer(updated).data,
        message="Order cancelled and stock restored.",
    )


def _scoped_payment_method_queryset(user, branch_filter_id=None):
    qs = PaymentMethod.objects.all()
    scope_ids = get_user_branch_scope_ids(user)
    if scope_ids is None:
        if branch_filter_id and branch_filter_id not in ("", "all"):
            try:
                branch_uuid = UUID(str(branch_filter_id))
            except (TypeError, ValueError):
                return qs.none()
            return qs.filter(Q(branch__isnull=True) | Q(branch_id=branch_uuid))
        return qs
    if not scope_ids:
        return qs.filter(branch__isnull=True)
    return qs.filter(Q(branch__isnull=True) | Q(branch_id__in=scope_ids))


def _resolve_payment_method_branch(user, branch_value):
    """Resolve and authorize the branch for a payment-method write.

    ``branch_value`` is the serializer-validated value: a ``Branch`` instance
    or ``None``. Returns a value suitable for ``serializer.save(branch=...)``
    (a Branch instance or None for global).
    """
    scope_ids = get_user_branch_scope_ids(user)
    if scope_ids is None:
        return branch_value
    if branch_value is None:
        if len(scope_ids) == 1:
            return Branch.objects.get(id=scope_ids[0])
        raise DomainAPIException(
            error_code=ErrorCode.PERMISSION_DENIED,
            user_message="Specify your assigned branch.",
            status_code=403,
        )
    if branch_value.id not in scope_ids:
        raise DomainAPIException(
            error_code=ErrorCode.PERMISSION_DENIED,
            user_message="You do not have access to this branch.",
            status_code=403,
        )
    return branch_value


def _assert_payment_method_write(user, instance):
    if is_tenant_admin_user(user):
        return
    if instance.branch_id is None:
        raise DomainAPIException(
            error_code=ErrorCode.PERMISSION_DENIED,
            user_message="Cannot modify a tenant-global payment method.",
            status_code=403,
        )
    scope_ids = get_user_branch_scope_ids(user)
    if not scope_ids or instance.branch_id not in scope_ids:
        raise DomainAPIException(
            error_code=ErrorCode.PERMISSION_DENIED,
            user_message="You do not have access to this branch.",
            status_code=403,
        )


@document_crud_view(
    tags=[POS_TENANT_TAG],
    operations={
        "GET": {
            "summary": "List POS payment methods",
            "description": (
                "Returns branch-visible POS payment methods (tenant-global plus "
                "the caller's branch-specific methods) ordered by sort_order then "
                "label. Supports ?search= (label/code), ?active=true|false, "
                "?gateway_slug=, and ?branch= (tenant admin filter). Requires pos "
                "view permission; branch-assigned users never see other branches' "
                "methods."
            ),
        },
        "POST": {
            "summary": "Create POS payment method",
            "description": (
                "Creates a tenant-global (branch omitted) or branch-specific "
                "payment method with flexible config_schema/config. Requires pos "
                "edit permission; branch-assigned users may only create methods "
                "for their own branch."
            ),
        },
    },
)
class PaymentMethodListCreateView(ModelCRUDView):
    permission_classes = [HasFeaturePermission.require("pos", "view")]
    queryset = PaymentMethod.objects.order_by("sort_order", "label")
    serializer_class = PaymentMethodSerializer
    pagination_class = None
    filter_backends: list = []

    def get_permissions(self):
        if self.request.method == "POST":
            return [HasFeaturePermission.require("pos", "edit")()]
        return super().get_permissions()

    def get_queryset(self):
        qs = _scoped_payment_method_queryset(
            self.request.user,
            self.request.query_params.get("branch"),
        ).order_by("sort_order", "label")

        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(Q(label__icontains=search) | Q(code__icontains=search))

        active = self.request.query_params.get("active", "").strip().lower()
        if active in ("true", "1", "yes", "on"):
            qs = qs.filter(is_active=True)
        elif active in ("false", "0", "no", "off"):
            qs = qs.filter(is_active=False)

        gateway_slug = self.request.query_params.get("gateway_slug", "").strip()
        if gateway_slug:
            qs = qs.filter(gateway_slug=gateway_slug)
        return qs

    def _create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        branch = _resolve_payment_method_branch(
            request.user, serializer.validated_data.get("branch")
        )
        instance = serializer.save(branch=branch)
        return success_response(
            data=self.get_serializer(instance).data,
            message=self.get_success_message("create"),
            http_status=status.HTTP_201_CREATED,
        )


@document_crud_view(
    tags=[POS_TENANT_TAG],
    operations={
        "GET": {
            "summary": "Retrieve POS payment method",
            "description": (
                "Returns a single POS payment method. Branch-assigned users "
                "receive 404 for methods scoped to another branch."
            ),
        },
        "PATCH": {
            "summary": "Update POS payment method",
            "description": (
                "Updates a POS payment method. Requires pos edit permission; "
                "branch-assigned users may only update their own branch's "
                "methods and cannot modify tenant-global methods."
            ),
        },
        "DELETE": {
            "summary": "Delete POS payment method",
            "description": (
                "Deletes a POS payment method. Requires pos edit permission; "
                "branch-assigned users may only delete their own branch's "
                "methods."
            ),
        },
    },
)
class PaymentMethodDetailView(PaymentMethodListCreateView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [HasFeaturePermission.require("pos", "view")()]
        return [HasFeaturePermission.require("pos", "edit")()]

    def get_object(self):
        queryset = self.filter_queryset(self.get_queryset())
        obj = queryset.filter(pk=self.kwargs.get("pk")).first()
        if obj is None:
            raise DomainAPIException(
                error_code=ErrorCode.NOT_FOUND,
                user_message="Payment method not found.",
                status_code=404,
            )
        return obj

    def _update(self, pk, request, partial=True):
        instance = self.get_object()
        _assert_payment_method_write(request.user, instance)
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        if "branch" in serializer.validated_data:
            _resolve_payment_method_branch(
                request.user, serializer.validated_data["branch"]
            )
        instance = serializer.save()
        return success_response(
            data=self.get_serializer(instance).data,
            message=self.get_success_message("update"),
        )

    def _destroy(self, pk):
        instance = self.get_object()
        _assert_payment_method_write(self.request.user, instance)
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


_POS_CONFIG_FIELDS = (
    "tax_rate",
    "tax_enabled",
    "currency",
    "loyalty_enabled",
    "points_per_discount_percent",
    "max_loyalty_discount_percent",
    "points_per_currency_unit",
    "min_subtotal_to_earn_points",
    "low_stock_threshold",
    "scan_sound_enabled",
)


def _effective_config_dict(base: POSConfig, override: POSBranchConfig | None) -> dict:
    data = {
        "tax_rate": str(base.tax_rate),
        "tax_enabled": base.tax_enabled,
        "currency": base.currency,
        "loyalty_enabled": base.loyalty_enabled,
        "points_per_discount_percent": base.points_per_discount_percent,
        "max_loyalty_discount_percent": base.max_loyalty_discount_percent,
        "points_per_currency_unit": str(base.points_per_currency_unit),
        "min_subtotal_to_earn_points": str(base.min_subtotal_to_earn_points),
        "low_stock_threshold": base.low_stock_threshold,
        "scan_sound_enabled": base.scan_sound_enabled,
    }
    if override is None:
        return data
    if override.tax_rate is not None:
        data["tax_rate"] = str(override.tax_rate)
    if override.tax_enabled is not None:
        data["tax_enabled"] = override.tax_enabled
    if override.currency:
        data["currency"] = override.currency
    if override.loyalty_enabled is not None:
        data["loyalty_enabled"] = override.loyalty_enabled
    if override.points_per_discount_percent is not None:
        data["points_per_discount_percent"] = override.points_per_discount_percent
    if override.max_loyalty_discount_percent is not None:
        data["max_loyalty_discount_percent"] = override.max_loyalty_discount_percent
    if override.points_per_currency_unit is not None:
        data["points_per_currency_unit"] = str(override.points_per_currency_unit)
    if override.min_subtotal_to_earn_points is not None:
        data["min_subtotal_to_earn_points"] = str(override.min_subtotal_to_earn_points)
    if override.low_stock_threshold is not None:
        data["low_stock_threshold"] = override.low_stock_threshold
    if override.scan_sound_enabled is not None:
        data["scan_sound_enabled"] = override.scan_sound_enabled
    return data


@extend_schema_view(
    get=extend_schema(
        tags=[POS_TENANT_TAG],
        summary="Get effective POS configuration",
        description=(
            "Returns the effective POS configuration for the caller. Without "
            "?branch= the tenant-wide POSConfig singleton is returned (lazily "
            "created on first read). With ?branch= the branch override fields "
            "are merged over the base singleton. Requires pos view permission; "
            "branch-assigned users may only read their own branch's effective "
            "config."
        ),
        responses=inventory_get_responses(POSConfigSerializer),
    ),
    patch=extend_schema(
        tags=[POS_TENANT_TAG],
        summary="Update POS configuration",
        description=(
            "PATCH without ?branch= updates the tenant-wide POSConfig singleton "
            "(tenant admins only). PATCH with ?branch=<own> creates or updates "
            "that branch's override (branch admins for their own branch only; "
            "tenant admins for any branch). Requires pos edit permission. "
            "Returns the effective merged config for the targeted scope."
        ),
        request=POSConfigSerializer,
        responses=inventory_post_responses(POSConfigSerializer, include_forbidden=True),
    ),
)
class POSConfigView(APIView):
    permission_classes = [HasFeaturePermission.require("pos", "view")]

    def get_permissions(self):
        if self.request.method == "PATCH":
            return [HasFeaturePermission.require("pos", "edit")()]
        return super().get_permissions()

    def get(self, request: Request) -> Response:
        branch_id = request.query_params.get("branch", "").strip()
        if branch_id:
            denied = _branch_access_response(request.user, branch_id)
            if denied is not None:
                return denied
        base = POSConfig.objects.first()
        if base is None:
            base = POSConfig.objects.create()
            base.refresh_from_db()
        override = None
        if branch_id:
            override = POSBranchConfig.objects.filter(branch_id=branch_id).first()
        return success_response(
            data=_effective_config_dict(base, override),
            message="POS configuration retrieved.",
        )

    def patch(self, request):
        branch_id = request.query_params.get("branch", "").strip()
        if branch_id:
            denied = _branch_access_response(request.user, branch_id)
            if denied is not None:
                return denied
        else:
            if not is_tenant_admin_user(request.user):
                return error_response(
                    message="Only tenant admins may update the base POS configuration.",
                    error_code=str(ErrorCode.PERMISSION_DENIED),
                    http_status=status.HTTP_403_FORBIDDEN,
                )

        base = POSConfig.objects.first()
        if base is None:
            base = POSConfig.objects.create()

        if branch_id:
            override, _ = POSBranchConfig.objects.get_or_create(branch_id=branch_id)
            serializer = POSBranchConfigSerializer(
                override, data=request.data, partial=True
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()
            override.refresh_from_db()
            return success_response(
                data=_effective_config_dict(base, override),
                message="POS branch configuration updated.",
            )

        serializer = POSConfigSerializer(base, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        base.refresh_from_db()
        return success_response(
            data=_effective_config_dict(base, None),
            message="POS configuration updated.",
        )


def _resolve_customer_branch(user, branch_value):
    """Resolve/authorize branch for a POS customer write (auto-pin branch user)."""
    scope_ids = get_user_branch_scope_ids(user)
    if scope_ids is None:
        return branch_value
    if branch_value is None:
        if len(scope_ids) == 1:
            return Branch.objects.get(id=scope_ids[0])
        raise DomainAPIException(
            error_code=ErrorCode.PERMISSION_DENIED,
            user_message="Specify your assigned branch.",
            status_code=403,
        )
    if branch_value.id not in scope_ids:
        raise DomainAPIException(
            error_code=ErrorCode.PERMISSION_DENIED,
            user_message="You do not have access to this branch.",
            status_code=403,
        )
    return branch_value


@document_crud_view(
    tags=[POS_TENANT_TAG],
    operations={
        "GET": {
            "summary": "List POS customers",
            "description": (
                "Returns POS customers with inline loyalty points, scoped to "
                "the caller's branch. Supports ?search= (name/phone/email), "
                "?loyalty_only=true (points_balance > 0), and ?branch= (tenant "
                "admin filter). Requires customers view permission; "
                "branch-assigned users see only their own branch's customers."
            ),
        },
        "POST": {
            "summary": "Create POS customer",
            "description": (
                "Creates a POS customer and auto-creates a LoyaltyAccount with "
                "points_balance 0. Requires customers edit permission; "
                "branch-assigned users have branch auto-pinned to their own "
                "branch and cannot create customers for another branch."
            ),
        },
    },
)
class POSCustomerListCreateView(ModelCRUDView):
    permission_classes = [HasFeaturePermission.require("customers", "view")]
    queryset = Customer.objects.select_related("loyalty_account").order_by("name")
    serializer_class = POSCustomerSerializer
    filter_backends: list = []

    def get_permissions(self):
        if self.request.method == "POST":
            return [HasFeaturePermission.require("customers", "edit")()]
        return super().get_permissions()

    def get_queryset(self):
        qs = scope_queryset_by_branch_access(
            Customer.objects.select_related("loyalty_account"),
            self.request.user,
            branch_field="branch_id",
            branch_filter_id=self.request.query_params.get("branch"),
        ).order_by("name")

        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(phone__icontains=search)
                | Q(email__icontains=search)
            )

        if self.request.query_params.get("loyalty_only", "").strip().lower() in (
            "1",
            "true",
            "yes",
            "on",
        ):
            qs = qs.filter(loyalty_account__points_balance__gt=0)
        return qs

    def _create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        branch = _resolve_customer_branch(
            request.user, serializer.validated_data.get("branch")
        )
        customer = serializer.save(branch=branch)
        LoyaltyAccount.objects.get_or_create(customer=customer)
        return success_response(
            data=self.get_serializer(customer).data,
            message=self.get_success_message("create"),
            http_status=status.HTTP_201_CREATED,
        )


@document_crud_view(
    tags=[POS_TENANT_TAG],
    operations={
        "GET": {
            "summary": "Retrieve POS customer",
            "description": (
                "Returns a single POS customer with inline loyalty points. "
                "Branch-assigned users receive 404 for customers in another "
                "branch."
            ),
        },
        "PATCH": {
            "summary": "Update POS customer",
            "description": (
                "Updates a POS customer. Requires customers edit permission; "
                "branch-assigned users may only update their own branch's "
                "customers."
            ),
        },
        "DELETE": {
            "summary": "Delete POS customer",
            "description": (
                "Deletes a POS customer. Requires customers edit permission; "
                "branch-assigned users may only delete their own branch's "
                "customers."
            ),
        },
    },
)
class POSCustomerDetailView(POSCustomerListCreateView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [HasFeaturePermission.require("customers", "view")()]
        return [HasFeaturePermission.require("customers", "edit")()]

    def get_object(self):
        queryset = self.filter_queryset(self.get_queryset())
        obj = queryset.filter(pk=self.kwargs.get("pk")).first()
        if obj is None:
            raise DomainAPIException(
                error_code=ErrorCode.NOT_FOUND,
                user_message="Customer not found.",
                status_code=404,
            )
        return obj

    def _update(self, pk, request, partial=True):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        if "branch" in serializer.validated_data:
            _resolve_customer_branch(request.user, serializer.validated_data["branch"])
        instance = serializer.save()
        return success_response(
            data=self.get_serializer(instance).data,
            message=self.get_success_message("update"),
        )

    def _destroy(self, pk):
        instance = self.get_object()
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
