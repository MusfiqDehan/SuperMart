from django.db import transaction

from rest_framework import status
from rest_framework.views import APIView

from apps.access.permissions import HasFeaturePermission
from apps.ecommerce.models import (
    Cart,
    EcommerceOrder,
    OrderStatusEvent,
    ProductReview,
    Wishlist,
)
from apps.ecommerce.serializers import (
    AdminOrderDetailSerializer,
    AdminOrderSerializer,
    AdminReviewSerializer,
    StorefrontSettingsSerializer,
)
from apps.ecommerce.services.access import get_storefront_settings
from apps.ecommerce.services.checkout import confirm_paid_order, release_order_stock
from apps.inventory.models import Product
from shared.responses import list_success_response, success_response, error_response
from shared.responses.error_codes import ErrorCode
from shared.tenancy.helpers import scope_queryset_by_branch_access


def scope_ecommerce_admin_queryset(
    queryset, user, branch_field: str, *, include_unscoped_storefront: bool = False
):
    """Restrict an ecommerce admin listing to the caller's branches.

    Storefront customer accounts are created with customer.branch=NULL; when
    include_unscoped_storefront=True, rows with NULL branch are kept visible to
    authorized ecommerce staff so branch-scoped staff are not blinded.
    """
    from django.db.models import Q
    from shared.tenancy.helpers import get_user_branch_scope_ids, is_tenant_admin_user

    if is_tenant_admin_user(user):
        return queryset
    scope_ids = get_user_branch_scope_ids(user)
    if scope_ids is None:
        return queryset
    if not scope_ids:
        return queryset.none()
    if include_unscoped_storefront:
        return queryset.filter(
            Q(**{f"{branch_field}__in": scope_ids})
            | Q(**{f"{branch_field}__isnull": True})
        )
    return scope_queryset_by_branch_access(queryset, user, branch_field=branch_field)


class AdminStorefrontSettingsView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [HasFeaturePermission.require("storefront", "view")()]
        # Reads and writes both live on `storefront`; `ecommerce_checkout` only
        # governs the checkout flow itself, so keying the write off it meant a
        # `storefront:view` user could not save the page they were allowed to open.
        return [HasFeaturePermission.require("storefront", "edit")()]

    def get(self, request):
        settings_row = get_storefront_settings()
        return success_response(data=StorefrontSettingsSerializer(settings_row).data)

    def patch(self, request):
        from apps.access.services.permissions import user_can

        settings_row = get_storefront_settings()
        data = request.data.copy() if isinstance(request.data, dict) else request.data
        if isinstance(data, dict):
            can_rename = user_can(request.user, "custom_store_name", "edit")
            can_recolor = user_can(request.user, "custom_theme_color", "edit")
            for cfg_key in ("draft_config", "published_config"):
                cfg = data.get(cfg_key)
                if not isinstance(cfg, dict):
                    continue
                cleaned_cfg = dict(cfg)
                if not can_rename:
                    cleaned_cfg.pop("storeName", None)
                    cleaned_cfg.pop("store_name", None)
                if not can_recolor:
                    cleaned_cfg.pop("primaryColor", None)
                    cleaned_cfg.pop("primary_color", None)
                    cleaned_cfg.pop("secondaryColor", None)
                    cleaned_cfg.pop("secondary_color", None)
                data[cfg_key] = cleaned_cfg

        serializer = StorefrontSettingsSerializer(
            settings_row, data=data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(data=serializer.data, message="Storefront settings saved.")


class AdminEcommerceOrdersView(APIView):
    permission_classes = [HasFeaturePermission.require("ecommerce_orders", "view")]

    def get(self, request):
        from shared.pagination import CursorPagination

        qs = scope_ecommerce_admin_queryset(
            EcommerceOrder.objects.all(), request.user, branch_field="branch_id"
        ).order_by("-created_at", "-pk")
        status_filter = request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        search = (request.query_params.get("search") or "").strip()
        if search:
            from django.db.models import Q

            qs = qs.filter(
                Q(order_number__icontains=search)
                | Q(email__icontains=search)
                | Q(phone__icontains=search)
            )
        paginator = CursorPagination()
        paginator.ordering = "-created_at"
        page = paginator.paginate_queryset(qs, request, view=self)
        items = AdminOrderSerializer(page if page is not None else qs[:100], many=True).data
        pagination = paginator.get_pagination_metadata() if page is not None else None
        return list_success_response(items=items, pagination=pagination)


class AdminEcommerceOrderDetailView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [HasFeaturePermission.require("ecommerce_orders", "view")()]
        return [HasFeaturePermission.require("ecommerce_orders", "edit")()]

    def get(self, request, order_id):
        order = (
            scope_ecommerce_admin_queryset(
                EcommerceOrder.objects.select_related(
                    "payment_transaction", "manual_payment"
                ).prefetch_related("lines", "events", "courier_shipments"),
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
                http_status=status.HTTP_404_NOT_FOUND,
            )
        return success_response(data=AdminOrderDetailSerializer(order).data)

    @transaction.atomic
    def patch(self, request, order_id):
        # Scoped lookup: an order outside the caller's branches must be
        # indistinguishable from one that does not exist, otherwise this endpoint
        # is both a tenant-wide data leak and a stock-mutation primitive.
        order = (
            scope_ecommerce_admin_queryset(
                EcommerceOrder.objects.select_for_update(),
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
                http_status=status.HTTP_404_NOT_FOUND,
            )
        previous_status = order.status
        next_status = request.data.get("status")
        terminal_statuses = {
            EcommerceOrder.STATUS_CANCELLED,
            EcommerceOrder.STATUS_EXPIRED,
            EcommerceOrder.STATUS_FULFILLED,
        }
        if (
            next_status
            and next_status != previous_status
            and previous_status in terminal_statuses
        ):
            return error_response(
                message=f"Cannot transition order from '{previous_status}' to '{next_status}'.",
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        if next_status == EcommerceOrder.STATUS_CANCELLED:
            release_order_stock(order, note="Cancelled by admin")
            order.status = EcommerceOrder.STATUS_CANCELLED
            order.save(update_fields=["status", "updated_at"])
        elif next_status == EcommerceOrder.STATUS_FULFILLING:
            order.status = EcommerceOrder.STATUS_FULFILLING
            order.save(update_fields=["status", "updated_at"])
        elif next_status == EcommerceOrder.STATUS_FULFILLED:
            order.status = EcommerceOrder.STATUS_FULFILLED
            from django.utils import timezone

            order.fulfilled_at = timezone.now()
            order.save(update_fields=["status", "fulfilled_at", "updated_at"])
        elif next_status == EcommerceOrder.STATUS_CONFIRMED:
            order = confirm_paid_order(order)
        if order.status != previous_status and next_status in {
            EcommerceOrder.STATUS_CANCELLED,
            EcommerceOrder.STATUS_FULFILLING,
            EcommerceOrder.STATUS_FULFILLED,
        }:
            OrderStatusEvent.objects.create(
                order=order, from_status=previous_status, to_status=order.status,
                is_published=True,
            )
        return success_response(data=AdminOrderSerializer(order).data)


class AdminEcommerceOrderVerifyPaymentView(APIView):
    """Approve or reject a manual bKash Personal payment submission."""

    permission_classes = [HasFeaturePermission.require("ecommerce_orders", "edit")]

    def post(self, request, order_id):
        from apps.integrations.services.bkash_personal import verify_bkash_personal_order

        order = (
            scope_ecommerce_admin_queryset(
                EcommerceOrder.objects.select_related("manual_payment"),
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
                http_status=status.HTTP_404_NOT_FOUND,
            )
        body = request.data if isinstance(request.data, dict) else {}
        try:
            updated = verify_bkash_personal_order(
                order=order,
                action=str(body.get("action") or ""),
                actor=request.user,
                note=str(body.get("note") or ""),
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                error_code=str(ErrorCode.VALIDATION_ERROR),
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data=AdminOrderDetailSerializer(updated).data,
            message="Manual payment verification updated.",
        )


class AdminEcommerceProductsView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [HasFeaturePermission.require("ecommerce_products", "view")()]
        return [HasFeaturePermission.require("ecommerce_products", "edit")()]

    def get(self, request):
        from django.db.models import Q

        qs = Product.objects.filter(is_active=True).order_by("name")
        search = (request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(sku__icontains=search))
        products = qs[:200]
        return list_success_response(
            items=[
                {
                    "id": str(p.id),
                    "name": p.name,
                    "sku": p.sku,
                    "price": str(p.price),
                    "is_published": p.is_published,
                    "storefront_featured": p.storefront_featured,
                }
                for p in products
            ]
        )

    def patch(self, request):
        product = Product.objects.filter(pk=request.data.get("id")).first()
        if product is None:
            return error_response(
                message="Product not found.",
                error_code=str(ErrorCode.PRODUCT_NOT_FOUND),
                http_status=404,
            )
        if "is_published" in request.data:
            product.is_published = bool(request.data["is_published"])
        if "storefront_featured" in request.data:
            product.storefront_featured = bool(request.data["storefront_featured"])
        product.save(update_fields=["is_published", "storefront_featured", "updated_at"])
        return success_response(
            data={
                "id": str(product.id),
                "is_published": product.is_published,
                "storefront_featured": product.storefront_featured,
            }
        )


class AdminEcommerceCartsView(APIView):
    permission_classes = [HasFeaturePermission.require("ecommerce_cart", "view")]

    def get(self, request):
        from django.db.models import Count

        carts = scope_ecommerce_admin_queryset(
            Cart.objects.annotate(item_count=Count("items")),
            request.user,
            branch_field="account__customer__branch_id",
            include_unscoped_storefront=True,
        )[:100]
        return list_success_response(
            items=[
                {
                    "id": str(c.id),
                    "kind": c.kind,
                    "item_count": c.item_count,
                    "updated_at": c.updated_at.isoformat(),
                }
                for c in carts
            ]
        )


class AdminEcommerceWishlistsView(APIView):
    permission_classes = [HasFeaturePermission.require("ecommerce_wishlist", "view")]

    def get(self, request):
        from django.db.models import Count

        wishlists = scope_ecommerce_admin_queryset(
            Wishlist.objects.annotate(item_count=Count("items")),
            request.user,
            branch_field="account__customer__branch_id",
            include_unscoped_storefront=True,
        )[:100]
        return list_success_response(
            items=[
                {
                    "id": str(w.id),
                    "account_id": str(w.account_id),
                    "item_count": w.item_count,
                }
                for w in wishlists
            ]
        )


class AdminEcommerceReviewsView(APIView):
    def get_permissions(self):
        # Moderating is an edit; simply listing reviews is a read.
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [HasFeaturePermission.require("ecommerce_reviews", "view")()]
        return [HasFeaturePermission.require("ecommerce_reviews", "edit")()]

    def get(self, request):
        reviews = scope_ecommerce_admin_queryset(
            ProductReview.objects.select_related("product", "account"),
            request.user,
            branch_field="account__customer__branch_id",
            include_unscoped_storefront=True,
        )[:200]
        return list_success_response(
            items=AdminReviewSerializer(reviews, many=True).data
        )

    def patch(self, request):
        review = (
            scope_ecommerce_admin_queryset(
                ProductReview.objects.select_related("product", "account"),
                request.user,
                branch_field="account__customer__branch_id",
                include_unscoped_storefront=True,
            )
            .filter(pk=request.data.get("id"))
            .first()
        )
        if review is None:
            return error_response(
                message="Review not found.",
                error_code=str(ErrorCode.NOT_FOUND),
                http_status=404,
            )
        if request.data.get("status") in {
            ProductReview.STATUS_APPROVED,
            ProductReview.STATUS_REJECTED,
            ProductReview.STATUS_PENDING,
        }:
            review.status = request.data["status"]
            from django.utils import timezone

            review.moderated_at = timezone.now()
            review.save(update_fields=["status", "moderated_at", "updated_at"])
        return success_response(data=AdminReviewSerializer(review).data)


class AdminEcommerceCustomersView(APIView):
    permission_classes = [HasFeaturePermission.require("ecommerce_customers", "view")]

    def get(self, request):
        from apps.ecommerce.models import CustomerAccount

        accounts = scope_ecommerce_admin_queryset(
            CustomerAccount.objects.select_related("customer"),
            request.user,
            branch_field="customer__branch_id",
            include_unscoped_storefront=True,
        )[:200]
        return list_success_response(
            items=[
                {
                    "id": str(a.id),
                    "email": a.email,
                    "name": a.customer.name,
                    "verified": a.is_verified,
                    "last_login_at": a.last_login_at.isoformat() if a.last_login_at else "",
                }
                for a in accounts
            ]
        )
