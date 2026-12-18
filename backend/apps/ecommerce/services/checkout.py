from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from django.utils.crypto import get_random_string

from apps.branch.models import Branch
from apps.ecommerce.auth import hash_secret, mint_secret
from apps.ecommerce.models import (
    Cart,
    EcommerceOrder,
    EcommerceOrderLine,
    OrderStatusEvent,
    StockReservation,
)
from apps.ecommerce.services.access import get_storefront_settings
from apps.inventory.models import (
    POSConfig,
    Product,
    ProductPackage,
    ProductVariant,
    StockLevel,
    StockMovement,
)
from apps.inventory.services.checkout import _effective_tax_rate
from apps.inventory.services.stock import StockService
from shared.responses.error_codes import ErrorCode
from shared.responses.exceptions import DomainAPIException


def _unit_price(product: Product, variant: ProductVariant | None, package: ProductPackage | None) -> Decimal:
    if variant is not None and variant.price:
        base = Decimal(variant.price)
    else:
        base = Decimal(product.price)
    if package is not None:
        return (base * Decimal(package.unit_quantity or 1)).quantize(Decimal("0.01"))
    return base


def _resolve_coupon_discount(
    coupon_code: str,
    subtotal: Decimal,
    *,
    branch_id=None,
    lock: bool = False,
    consume: bool = False,
) -> tuple[Decimal, str]:
    code = (coupon_code or "").strip()
    if not code:
        return Decimal("0.00"), ""
    from django.db.models import F
    from apps.inventory.models import Coupon

    qs = Coupon.objects.select_related("promotion").filter(
        code__iexact=code, is_active=True
    )
    if lock:
        qs = qs.select_for_update()
    coupon = qs.first()
    if coupon is None:
        raise DomainAPIException(
            error_code=ErrorCode.VALIDATION_ERROR,
            user_message="Invalid or inactive coupon code.",
            status_code=400,
        )
    if coupon.usage_limit and coupon.used_count >= coupon.usage_limit:
        raise DomainAPIException(
            error_code=ErrorCode.VALIDATION_ERROR,
            user_message="Coupon usage limit has been reached.",
            status_code=400,
        )
    promo = coupon.promotion
    now = timezone.now()
    if not promo.is_active:
        raise DomainAPIException(
            error_code=ErrorCode.VALIDATION_ERROR,
            user_message="Coupon promotion is no longer active.",
            status_code=400,
        )
    if (
        branch_id is not None
        and promo.branch_id is not None
        and str(promo.branch_id) != str(branch_id)
    ):
        raise DomainAPIException(
            error_code=ErrorCode.VALIDATION_ERROR,
            user_message="Coupon is not valid for this branch.",
            status_code=400,
        )
    if promo.valid_from and now < promo.valid_from:
        raise DomainAPIException(
            error_code=ErrorCode.VALIDATION_ERROR,
            user_message="Coupon is not valid yet.",
            status_code=400,
        )
    if promo.valid_to and now > promo.valid_to:
        raise DomainAPIException(
            error_code=ErrorCode.VALIDATION_ERROR,
            user_message="Coupon has expired.",
            status_code=400,
        )
    if promo.promotion_type == "percentage":
        disc = (subtotal * Decimal(promo.discount_value) / Decimal("100")).quantize(
            Decimal("0.01")
        )
    else:
        disc = Decimal(promo.discount_value).quantize(Decimal("0.01"))
    if consume:
        Coupon.objects.filter(pk=coupon.pk).update(used_count=F("used_count") + 1)
    return min(subtotal, max(Decimal("0.00"), disc)), coupon.code


def _resolve_delivery_fee(
    subtotal: Decimal, *, settings_row, shipping_method_id=None
) -> tuple[Decimal, str]:
    from apps.ecommerce.models import ShippingMethod

    if shipping_method_id:
        sm = ShippingMethod.objects.filter(pk=shipping_method_id, is_active=True).first()
        if sm is not None:
            if sm.free_above is not None and subtotal >= sm.free_above:
                return Decimal("0.00"), sm.name
            return Decimal(sm.price).quantize(Decimal("0.01")), sm.name
    return Decimal(settings_row.flat_delivery_fee).quantize(Decimal("0.01")), "Standard Delivery"


def quote_cart(
    cart: Cart,
    *,
    branch: Branch,
    coupon_code: str = "",
    shipping_method_id=None,
    lock_and_consume_coupon: bool = False,
) -> dict:
    settings_row = get_storefront_settings()
    tax_rate = _effective_tax_rate(branch) or Decimal("0")
    config = POSConfig.objects.first()
    currency = config.currency if config else "USD"
    lines = []
    subtotal = Decimal("0")
    for item in cart.items.select_related("product", "variant", "product_package"):
        unit = _unit_price(item.product, item.variant, item.product_package)
        line_total = (unit * item.quantity).quantize(Decimal("0.01"))
        subtotal += line_total
        lines.append(
            {
                "id": str(item.id),
                "product_id": str(item.product_id),
                "variant_id": str(item.variant_id) if item.variant_id else None,
                "name": item.product.name,
                "slug": item.product.slug,
                "sku": item.variant.sku if item.variant else item.product.sku,
                "image": (item.product.images[0] if item.product.images else ""),
                "quantity": str(item.quantity),
                "unit_price": str(unit),
                "line_total": str(line_total),
            }
        )
    discount_total, applied_code = _resolve_coupon_discount(
        coupon_code,
        subtotal,
        branch_id=branch.id if branch is not None else None,
        lock=lock_and_consume_coupon,
        consume=lock_and_consume_coupon,
    )
    taxable = max(Decimal("0.00"), subtotal - discount_total)
    tax_total = (taxable * tax_rate).quantize(Decimal("0.01")) if tax_rate else Decimal("0")
    delivery, shipping_name = _resolve_delivery_fee(
        subtotal, settings_row=settings_row, shipping_method_id=shipping_method_id
    )
    grand = taxable + tax_total + delivery
    return {
        "currency": currency,
        "lines": lines,
        "subtotal": str(subtotal),
        "discount_total": str(discount_total),
        "coupon_code": applied_code,
        "tax_total": str(tax_total),
        "delivery_fee": str(delivery),
        "shipping_method_name": shipping_name,
        "grand_total": str(grand),
        "tax_rate": str(tax_rate),
    }


def _lock_stock_levels(branch: Branch, items) -> dict:
    specs = []
    product_ids = set()
    for item in items:
        if item.variant_id and item.variant and item.variant.product_id != item.product_id:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                status_code=400,
                user_message="Invalid product variant in cart.",
            )
        if item.product_package_id and item.product_package and item.product_package.product_id != item.product_id:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                status_code=400,
                user_message="Invalid product package in cart.",
            )
        product_ids.add(item.product_id)
        specs.append((item.product_id, item.variant_id, item.product_package_id, item.quantity, item))
    levels = {}
    # Scope row locks strictly to the cart's product_ids (never lock the whole branch).
    query = StockLevel.objects.select_for_update().filter(
        location_type=StockLevel.LOCATION_BRANCH,
        branch=branch,
        product_id__in=product_ids,
    )
    for level in query.order_by("id"):
        key = (level.product_id, level.variant_id, level.product_package_id)
        levels[key] = level
    locked = {}
    required_by_level: dict = {}
    for product_id, variant_id, package_id, qty, item in specs:
        key = (product_id, variant_id, package_id)
        level = levels.get(key)
        if level is None:
            if item.product_package is not None:
                level = StockService.get_or_create_branch_package_stock(
                    branch=branch, product_package=item.product_package
                )
            else:
                level = StockService.get_or_create_branch_stock(
                    branch=branch, product=item.product, variant=item.variant
                )
            level = StockLevel.objects.select_for_update().get(pk=level.pk)
            levels[key] = level
        required_by_level[level.pk] = required_by_level.get(level.pk, Decimal("0")) + qty
        if level.quantity < required_by_level[level.pk]:
            raise DomainAPIException(
                error_code=ErrorCode.INSUFFICIENT_STOCK,
                status_code=400,
                user_message=f"Insufficient stock for {item.product.name}.",
            )
        locked[item.id] = level
    return locked


@transaction.atomic
def place_order(
    *,
    cart: Cart,
    branch: Branch,
    payment_method: str,
    email: str,
    phone: str,
    shipping: dict,
    idempotency_key: str,
    account=None,
    customer=None,
    coupon_code: str = "",
    shipping_method_id=None,
    tenant=None,
    bkash_sender_number: str = "",
    bkash_trx_id: str = "",
) -> tuple[EcommerceOrder, str]:
    existing = EcommerceOrder.objects.filter(idempotency_key=idempotency_key).first()
    if existing is not None:
        owner_mismatch = False
        if account is not None:
            if existing.account_id != account.id:
                owner_mismatch = True
        else:
            if existing.account_id is not None or (
                email and existing.email and existing.email.lower() != email.strip().lower()
            ):
                owner_mismatch = True
        if owner_mismatch:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Idempotency key belongs to a different checkout session.",
                status_code=409,
            )
        return existing, ""

    settings_row = get_storefront_settings()
    if payment_method == EcommerceOrder.PAYMENT_COD and not settings_row.cod_enabled:
        raise DomainAPIException(
            error_code=ErrorCode.VALIDATION_ERROR,
            user_message="Cash on delivery is not available.",
            status_code=400,
        )
    if payment_method == EcommerceOrder.PAYMENT_SSLCOMMERZ:
        if not settings_row.sslcommerz_enabled:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="SSLCommerz online payment is not available.",
                status_code=400,
            )
        if tenant is not None:
            from apps.integrations.registry import SLUG_SSLCOMMERZ
            from apps.integrations.services.gating import is_plugin_entitled_for_tenant

            if not is_plugin_entitled_for_tenant(tenant, SLUG_SSLCOMMERZ):
                raise DomainAPIException(
                    error_code=ErrorCode.PERMISSION_DENIED,
                    user_message="SSLCommerz payment gateway is not enabled for this store.",
                    status_code=403,
                )

    bkash_personal_info = None
    if payment_method == EcommerceOrder.PAYMENT_BKASH_PERSONAL:
        from apps.integrations.services.bkash_personal import (
            BD_MOBILE_RE,
            calculate_extra_charge,
            get_public_bkash_personal_info,
            normalize_bd_phone,
        )

        bkash_personal_info = get_public_bkash_personal_info(tenant)
        if bkash_personal_info is None:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="bKash Personal payment is not available for this store.",
                status_code=400,
            )
        sender_norm = normalize_bd_phone(bkash_sender_number)
        trx_clean = (bkash_trx_id or "").strip()
        if not BD_MOBILE_RE.match(sender_norm):
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Enter a valid 11-digit bKash sender mobile number.",
                status_code=400,
            )
        if len(trx_clean) < 5:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Enter a valid bKash Transaction ID (TrxID).",
                status_code=400,
            )

    if payment_method == EcommerceOrder.PAYMENT_BKASH_MERCHANT:
        from apps.integrations.registry import SLUG_BKASH_MERCHANT
        from apps.integrations.services.gating import is_plugin_runtime_ready

        ready, _ = is_plugin_runtime_ready(tenant, SLUG_BKASH_MERCHANT)
        if not ready:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="bKash Merchant payment is not available for this store.",
                status_code=400,
            )
    if payment_method == EcommerceOrder.PAYMENT_STRIPE:
        from apps.integrations.registry import SLUG_STRIPE
        from apps.integrations.services.gating import is_plugin_runtime_ready

        ready, _ = is_plugin_runtime_ready(tenant, SLUG_STRIPE)
        if not ready:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Stripe online payment is not available for this store.",
                status_code=400,
            )
    if not cart.items.exists():
        raise DomainAPIException(
            error_code=ErrorCode.VALIDATION_ERROR,
            user_message="Your cart is empty.",
            status_code=400,
        )

    quote = quote_cart(
        cart,
        branch=branch,
        coupon_code=coupon_code,
        shipping_method_id=shipping_method_id,
        lock_and_consume_coupon=True,
    )
    items = list(cart.items.select_related("product", "variant", "product_package"))
    locked = _lock_stock_levels(branch, items)
    guest_raw = mint_secret() if account is None else ""
    now = timezone.now()
    timeout = settings_row.reservation_timeout_minutes or 30
    extra_fee = Decimal("0.00")
    grand_total_val = Decimal(quote["grand_total"])
    if payment_method == EcommerceOrder.PAYMENT_BKASH_PERSONAL and bkash_personal_info:
        from apps.integrations.services.bkash_personal import calculate_extra_charge

        pct = Decimal(str(bkash_personal_info.get("extra_charge_percent") or "0"))
        extra_fee = calculate_extra_charge(grand_total_val, pct)
        grand_total_val = (grand_total_val + extra_fee).quantize(Decimal("0.01"))

    if payment_method == EcommerceOrder.PAYMENT_COD:
        status = EcommerceOrder.STATUS_CONFIRMED
        expires_at = None
        confirmed_at = now
    elif payment_method == EcommerceOrder.PAYMENT_BKASH_PERSONAL:
        # Exempt from 30-min payment expiry while awaiting tenant admin verification
        status = EcommerceOrder.STATUS_PENDING_VERIFICATION
        expires_at = None
        confirmed_at = None
    else:
        status = EcommerceOrder.STATUS_PENDING_PAYMENT
        expires_at = now + timedelta(minutes=timeout)
        confirmed_at = None

    order = EcommerceOrder.objects.create(
        order_number=f"EC-{get_random_string(8).upper()}",
        idempotency_key=idempotency_key,
        guest_access_hash=hash_secret(guest_raw) if guest_raw else "",
        account=account,
        customer=customer or (account.customer if account else None),
        branch=branch,
        status=status,
        payment_method=payment_method,
        currency=quote["currency"],
        subtotal=quote["subtotal"],
        discount_total=quote["discount_total"],
        coupon_code=quote["coupon_code"],
        shipping_method_name=quote["shipping_method_name"],
        tax_total=quote["tax_total"],
        delivery_fee=quote["delivery_fee"],
        extra_fee_total=extra_fee,
        grand_total=grand_total_val,
        email=email,
        phone=phone,
        shipping_snapshot=shipping or {},
        expires_at=expires_at,
        confirmed_at=confirmed_at,
        is_published=True,
    )
    if payment_method == EcommerceOrder.PAYMENT_BKASH_PERSONAL and bkash_personal_info:
        from apps.billing.models import PaymentTransaction
        from apps.ecommerce.models import ManualPaymentSubmission
        from apps.integrations.services.bkash_personal import normalize_bd_phone

        txn = PaymentTransaction.objects.create(
            tran_id=f"bkashp_{order.id.hex[:16]}",
            gateway_slug="bkash_personal",
            amount=grand_total_val,
            currency=quote["currency"],
            status=PaymentTransaction.STATUS_PENDING,
            source_type="ecommerce_order",
            source_id=order.id,
            val_id=(bkash_trx_id or "").strip(),
            is_published=True,
        )
        order.payment_transaction = txn
        order.save(update_fields=["payment_transaction", "updated_at"])
        ManualPaymentSubmission.objects.create(
            order=order,
            provider="bkash_personal",
            receiver_number=bkash_personal_info["phone_number"],
            sender_number=normalize_bd_phone(bkash_sender_number),
            trx_id=(bkash_trx_id or "").strip(),
            amount=grand_total_val,
            extra_charge_amount=extra_fee,
            status=ManualPaymentSubmission.STATUS_PENDING,
            is_published=True,
        )
    OrderStatusEvent.objects.create(order=order, to_status=status, is_published=True)
    tax_rate = Decimal(quote["tax_rate"])
    for item in items:
        unit = _unit_price(item.product, item.variant, item.product_package)
        line_total = (unit * item.quantity).quantize(Decimal("0.01"))
        EcommerceOrderLine.objects.create(
            order=order,
            product=item.product,
            variant=item.variant,
            product_package=item.product_package,
            sku=item.variant.sku if item.variant else item.product.sku,
            name=item.product.name,
            quantity=item.quantity,
            unit_price=unit,
            line_total=line_total,
            tax_amount=(line_total * tax_rate).quantize(Decimal("0.01")),
            is_published=True,
        )
        level = locked[item.id]
        StockService.decrement(
            stock_level_id=level.id,
            quantity=item.quantity,
            movement_type=StockMovement.MOVEMENT_ECOMMERCE_RESERVE,
            reference_type="ecommerce_order",
            reference_id=order.id,
            notes="Storefront reservation",
        )
        StockReservation.objects.create(
            order=order,
            stock_level=level,
            quantity=item.quantity,
            expires_at=order.expires_at or now,
            is_published=True,
        )
    cart.items.all().delete()
    if payment_method == EcommerceOrder.PAYMENT_COD:
        StockReservation.objects.filter(order=order).update(
            status=StockReservation.STATUS_CONSUMED
        )
        _enqueue_whatsapp_order_confirmed(order)
    return order, guest_raw


@transaction.atomic
def release_order_stock(order: EcommerceOrder, *, note: str = "") -> None:
    if order.stock_released_at:
        return
    reservations = list(
        StockReservation.objects.select_for_update().filter(
            order=order, status=StockReservation.STATUS_RESERVED
        )
    )
    for reservation in reservations:
        StockService.increment(
            stock_level_id=reservation.stock_level_id,
            quantity=reservation.quantity,
            movement_type=StockMovement.MOVEMENT_ECOMMERCE_RELEASE,
            reference_type="ecommerce_order",
            reference_id=order.id,
            notes=note or "Release reserved storefront stock",
        )
        reservation.status = StockReservation.STATUS_RELEASED
        reservation.released_at = timezone.now()
        reservation.save(update_fields=["status", "released_at", "updated_at"])
    order.stock_released_at = timezone.now()
    order.save(update_fields=["stock_released_at", "updated_at"])


@transaction.atomic
def confirm_paid_order(order: EcommerceOrder) -> EcommerceOrder:
    order = EcommerceOrder.objects.select_for_update().get(pk=order.pk)
    if order.status == EcommerceOrder.STATUS_CONFIRMED:
        return order
    if order.status == EcommerceOrder.STATUS_PAID_UNFULFILLABLE:
        return order
    late = bool(order.stock_released_at) or order.status in {
        EcommerceOrder.STATUS_EXPIRED,
        EcommerceOrder.STATUS_CANCELLED,
    }
    if late:
        previous = order.status
        order.status = EcommerceOrder.STATUS_PAID_UNFULFILLABLE
        order.save(update_fields=["status", "updated_at"])
        OrderStatusEvent.objects.create(
            order=order,
            from_status=previous,
            to_status=order.status,
            note="Late payment after reservation expiry",
            is_published=True,
        )
        return order
    previous = order.status
    order.status = EcommerceOrder.STATUS_CONFIRMED
    order.confirmed_at = timezone.now()
    order.save(update_fields=["status", "confirmed_at", "updated_at"])
    StockReservation.objects.filter(
        order=order, status=StockReservation.STATUS_RESERVED
    ).update(status=StockReservation.STATUS_CONSUMED)
    OrderStatusEvent.objects.create(
        order=order, from_status=previous, to_status=order.status, is_published=True
    )
    _enqueue_whatsapp_order_confirmed(order)
    return order


def _enqueue_whatsapp_order_confirmed(order: EcommerceOrder) -> None:
    try:
        from django.db import connection
        from apps.integrations.tasks import send_whatsapp_order_notification_task

        schema_name = getattr(connection, "schema_name", "")
        if not schema_name or schema_name == "public" or not order.phone:
            return
        shipping = order.shipping_snapshot or {}
        customer_name = str(shipping.get("full_name") or order.email or "Customer")
        transaction.on_commit(
            lambda: send_whatsapp_order_notification_task.delay(
                schema_name=schema_name,
                event_kind="order_confirmed",
                customer_phone=order.phone,
                order_number=order.order_number,
                customer_name=customer_name,
                total_display=f"{order.currency} {order.grand_total}",
            )
        )
    except Exception:
        pass


@transaction.atomic
def expire_pending_order(order: EcommerceOrder) -> None:
    order = EcommerceOrder.objects.select_for_update().get(pk=order.pk)
    if order.status != EcommerceOrder.STATUS_PENDING_PAYMENT:
        return
    release_order_stock(order, note="Payment expired")
    previous = order.status
    order.status = EcommerceOrder.STATUS_EXPIRED
    order.save(update_fields=["status", "updated_at"])
    OrderStatusEvent.objects.create(
        order=order, from_status=previous, to_status=order.status, is_published=True
    )
