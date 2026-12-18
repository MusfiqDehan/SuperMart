"""POS checkout service — atomic sale creation with stock decrement."""

from __future__ import annotations

import time
from decimal import Decimal

from django.db import IntegrityError, connection, transaction
from opentelemetry import trace

from shared.observability.metrics import record_pos_checkout

from apps.branch.models import Branch
from apps.inventory.models import (
    Coupon,
    Customer,
    GiftVoucher,
    LoyaltyAccount,
    PaymentMethod,
    POSBranchConfig,
    POSConfig,
    Product,
    ProductPackage,
    ProductVariant,
    Sale,
    SaleDiscount,
    SaleLine,
    SalePayment,
    StockLevel,
    StockMovement,
)
from apps.inventory.services.cash_register import CashRegisterService
from apps.inventory.services.promotion import PromotionService
from apps.inventory.services.pos_catalog import assert_product_sellable
from apps.inventory.services.stock import StockService
from apps.inventory.utils import generate_ref_number
from shared.cache.helpers import get_cached_value
from shared.responses.error_codes import ErrorCode
from shared.responses.exceptions import DomainAPIException


def _effective_tax_rate(branch: Branch) -> Decimal | None:
    """Return the effective tax rate for a branch, or None when tax is off."""
    schema = connection.schema_name

    def load_tenant_config() -> dict | None:
        config = POSConfig.objects.first()
        if config is None:
            return None
        return {
            "tax_enabled": config.tax_enabled,
            "tax_rate": str(config.tax_rate),
        }

    def load_branch_override() -> dict | None:
        override = POSBranchConfig.objects.filter(branch=branch).first()
        if override is None:
            return None
        return {
            "tax_enabled": override.tax_enabled,
            "tax_rate": None if override.tax_rate is None else str(override.tax_rate),
        }

    config = get_cached_value(f"posconfig:{schema}", 120, load_tenant_config)
    if config is None:
        return None
    override = get_cached_value(
        f"posbranchconfig:{schema}:{branch.id}", 120, load_branch_override
    )
    tax_enabled = config["tax_enabled"]
    if override is not None and override["tax_enabled"] is not None:
        tax_enabled = override["tax_enabled"]
    if not tax_enabled:
        return None
    rate = Decimal(config["tax_rate"])
    if override is not None and override["tax_rate"] is not None:
        rate = Decimal(override["tax_rate"])
    return rate


def _validate_payment_methods(branch: Branch, payments: list[dict]) -> None:
    """Ensure each payment method is branch-visible/active or a legacy choice."""
    codes = {p["method"] for p in payments}
    for code in codes:
        visible_active = (
            PaymentMethod.objects.filter(
                code=code,
                is_active=True,
                branch__isnull=True,
            ).exists()
            or PaymentMethod.objects.filter(
                code=code,
                is_active=True,
                branch=branch,
            ).exists()
        )
        if visible_active:
            continue
        if code not in dict(SalePayment.METHOD_CHOICES):
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message=f"Payment method '{code}' is not available for this branch.",
                status_code=400,
            )


class CheckoutService:
    @classmethod
    def checkout(
        cls,
        *,
        branch: Branch,
        cashier,
        lines: list[dict],
        payments: list[dict],
        customer: Customer | None = None,
        coupon_code: str | None = None,
        voucher_code: str | None = None,
        loyalty_points: int = 0,
        idempotency_key: str | None = None,
        notes: str = "",
    ) -> Sale:
        tracer = trace.get_tracer("supermart.pos")
        started = time.monotonic()
        with tracer.start_as_current_span(
            "pos.checkout",
            attributes={
                "pos.line_count": len(lines or []),
                "pos.payment_count": len(payments or []),
            },
        ) as span:
            try:
                sale = cls._checkout_tx(
                    branch=branch,
                    cashier=cashier,
                    lines=lines,
                    payments=payments,
                    customer=customer,
                    coupon_code=coupon_code,
                    voucher_code=voucher_code,
                    loyalty_points=loyalty_points,
                    idempotency_key=idempotency_key,
                    notes=notes,
                )
            except Exception as exc:
                span.record_exception(exc)
                record_pos_checkout(
                    outcome="failure",
                    duration_seconds=time.monotonic() - started,
                )
                raise
            record_pos_checkout(
                outcome="success",
                duration_seconds=time.monotonic() - started,
            )
            return sale

    @classmethod
    @transaction.atomic
    def _checkout_tx(
        cls,
        *,
        branch: Branch,
        cashier,
        lines: list[dict],
        payments: list[dict],
        customer: Customer | None = None,
        coupon_code: str | None = None,
        voucher_code: str | None = None,
        loyalty_points: int = 0,
        idempotency_key: str | None = None,
        notes: str = "",
    ) -> Sale:
        if not idempotency_key:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="idempotency_key is required.",
            )
        existing = (
            Sale.objects.select_for_update()
            .filter(idempotency_key=idempotency_key)
            .first()
        )
        if existing:
            if existing.branch_id != branch.id:
                raise DomainAPIException(
                    error_code=ErrorCode.VALIDATION_ERROR,
                    user_message="Idempotency key already used in another branch.",
                    status_code=409,
                )
            return existing

        if loyalty_points < 0:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="loyalty_points cannot be negative.",
            )

        _validate_payment_methods(branch, payments)
        for p in payments:
            try:
                p_amount = Decimal(str(p.get("amount")))
            except Exception as exc:
                raise DomainAPIException(
                    error_code=ErrorCode.VALIDATION_ERROR,
                    user_message="Payment amount must be numeric.",
                ) from exc
            if p_amount < Decimal("0"):
                raise DomainAPIException(
                    error_code=ErrorCode.VALIDATION_ERROR,
                    user_message="Payment amount cannot be negative.",
                )

        subtotal = Decimal("0")
        sale_lines: list[
            tuple[
                Product,
                ProductVariant | None,
                ProductPackage | None,
                Decimal,
                Decimal,
                StockLevel,
            ]
        ] = []

        for entry in lines:
            product = entry["product"]
            assert_product_sellable(product)
            variant = entry.get("variant")
            package = entry.get("package")
            if variant is not None and variant.product_id != product.id:
                raise DomainAPIException(
                    error_code=ErrorCode.VALIDATION_ERROR,
                    user_message="Variant does not belong to product.",
                )
            if package is not None and package.product_id != product.id:
                raise DomainAPIException(
                    error_code=ErrorCode.VALIDATION_ERROR,
                    user_message="Package does not belong to product.",
                )
            try:
                qty = Decimal(str(entry["quantity"]))
            except Exception as exc:
                raise DomainAPIException(
                    error_code=ErrorCode.VALIDATION_ERROR,
                    user_message="Line quantity must be numeric.",
                ) from exc
            if qty <= Decimal("0"):
                raise DomainAPIException(
                    error_code=ErrorCode.VALIDATION_ERROR,
                    user_message="Line quantity must be greater than zero.",
                )
            if package:
                pkg_price = getattr(package, "price", None)
                if pkg_price is not None and Decimal(pkg_price) > 0:
                    unit_price = Decimal(pkg_price)
                else:
                    unit_price = (
                        Decimal(product.price) * Decimal(package.unit_quantity or 1)
                    ).quantize(Decimal("0.01"))
                stock_level = StockService.get_or_create_branch_package_stock(
                    branch=branch, product_package=package
                )
            elif variant:
                unit_price = Decimal(variant.price if variant.price is not None else product.price)
                stock_level = StockService.get_or_create_branch_stock(
                    branch=branch, product=product, variant=variant
                )
            else:
                unit_price = Decimal(product.price)
                stock_level = StockService.get_or_create_branch_stock(
                    branch=branch, product=product, variant=variant
                )
            line_total = qty * unit_price
            subtotal += line_total
            sale_lines.append(
                (product, variant, package, qty, unit_price, stock_level)
            )

        # Lock unique stock rows in pk order and aggregate total required qty
        # across duplicate lines referencing the same StockLevel.
        required_by_pk: dict = {}
        for _, _, _, qty, _, stock_level in sale_lines:
            required_by_pk[stock_level.pk] = (
                required_by_pk.get(stock_level.pk, Decimal("0")) + qty
            )
        locked_map: dict = {}
        for pk in sorted(required_by_pk.keys()):
            locked = StockLevel.objects.select_for_update().get(pk=pk)
            if locked.quantity < required_by_pk[pk]:
                raise DomainAPIException(
                    error_code=ErrorCode.INSUFFICIENT_STOCK,
                    status_code=400,
                )
            locked_map[pk] = locked
        sale_lines = [
            (product, variant, package, qty, unit_price, locked_map[stock_level.pk])
            for product, variant, package, qty, unit_price, stock_level in sale_lines
        ]

        discount_total = Decimal("0")
        coupon: Coupon | None = None
        voucher: GiftVoucher | None = None
        voucher_discount = Decimal("0")
        loyalty_discount = Decimal("0")
        loyalty_account: LoyaltyAccount | None = None

        if coupon_code:
            coupon, coupon_discount = PromotionService.validate_coupon(
                coupon_code, lock=True, branch_id=branch.id
            )
            discount_total += min(
                (
                    subtotal * coupon_discount / Decimal("100")
                    if coupon.promotion.promotion_type == "percentage"
                    else coupon_discount
                ),
                subtotal,
            )

        if voucher_code:
            voucher, voucher_discount = PromotionService.validate_voucher(
                voucher_code, max(Decimal("0"), subtotal - discount_total), lock=True
            )
            discount_total += voucher_discount

        if customer and loyalty_points:
            loyalty_account = getattr(customer, "loyalty_account", None)
            if loyalty_account is None:
                raise DomainAPIException(
                    error_code=ErrorCode.VALIDATION_ERROR,
                    user_message="Customer has no loyalty account.",
                )
            loyalty_account = LoyaltyAccount.objects.select_for_update().get(
                pk=loyalty_account.pk
            )
            loyalty_discount = PromotionService.validate_loyalty(
                loyalty_account, loyalty_points
            )
            discount_total += loyalty_discount

        discount_total = min(subtotal, max(Decimal("0"), discount_total))
        taxable = max(Decimal("0"), subtotal - discount_total)
        tax_rate = _effective_tax_rate(branch)
        tax = Decimal("0")
        if tax_rate is not None:
            tax = (taxable * tax_rate).quantize(Decimal("0.01"))
        total = max(Decimal("0"), taxable + tax)

        payment_total = sum(Decimal(str(p["amount"])) for p in payments)
        if payment_total != total:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Payment total must equal sale total.",
            )

        try:
            sale = Sale.objects.create(
                branch=branch,
                customer=customer,
                cashier=cashier,
                status=Sale.STATUS_COMPLETED,
                subtotal=subtotal,
                tax=tax,
                discount=discount_total,
                total=total,
                ref_number=generate_ref_number("SALE"),
                idempotency_key=idempotency_key,
                notes=notes,
            )
        except IntegrityError:
            existing = Sale.objects.filter(idempotency_key=idempotency_key).first()
            if existing:
                return existing
            raise

        for product, variant, package, qty, unit_price, locked in sale_lines:
            line_total = qty * unit_price
            SaleLine.objects.create(
                sale=sale,
                product=product,
                variant=variant,
                product_package=package,
                quantity=qty,
                unit_price=unit_price,
                line_total=line_total,
            )
            StockService._apply_delta(
                stock_level=locked,
                delta=-abs(qty),
                movement_type=StockMovement.MOVEMENT_SALE,
                reference_type="sale",
                reference_id=sale.id,
                performed_by=cashier,
            )

        for payment in payments:
            SalePayment.objects.create(
                sale=sale,
                method=payment["method"],
                amount=Decimal(str(payment["amount"])),
                reference=payment.get("reference", ""),
            )

        CashRegisterService.record_sale_payments(
            sale=sale,
            payments=payments,
            user=cashier,
        )

        if coupon:
            SaleDiscount.objects.create(
                sale=sale,
                discount_type=SaleDiscount.TYPE_COUPON,
                reference_id=coupon.id,
                amount=discount_total,
            )
            PromotionService.consume_coupon(coupon)
        if voucher:
            SaleDiscount.objects.create(
                sale=sale,
                discount_type=SaleDiscount.TYPE_VOUCHER,
                reference_id=voucher.id,
                amount=voucher_discount,
            )
            PromotionService.consume_voucher(voucher, voucher_discount)
        if loyalty_account and loyalty_points:
            SaleDiscount.objects.create(
                sale=sale,
                discount_type=SaleDiscount.TYPE_LOYALTY,
                reference_id=loyalty_account.id,
                amount=loyalty_discount,
            )
            PromotionService.consume_loyalty(loyalty_account, loyalty_points)

        return sale

    @classmethod
    @transaction.atomic
    def cancel_sale(cls, sale: Sale, user=None) -> Sale:
        sale = Sale.objects.select_for_update().get(pk=sale.pk)
        if sale.status == Sale.STATUS_CANCELLED:
            return sale
        if sale.status != Sale.STATUS_COMPLETED:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Only completed sales can be cancelled.",
            )
        for line in sale.lines.select_related("product", "variant", "product_package"):
            if line.product_package_id:
                StockService.increment_branch_package(
                    branch=sale.branch,
                    product_package=line.product_package,
                    quantity=line.quantity,
                    movement_type=StockMovement.MOVEMENT_SALE_CANCEL,
                    reference_type="sale",
                    reference_id=sale.id,
                    performed_by=user,
                )
            else:
                StockService.increment_branch_product(
                    branch=sale.branch,
                    product=line.product,
                    variant=line.variant,
                    quantity=line.quantity,
                    movement_type=StockMovement.MOVEMENT_SALE_CANCEL,
                    reference_type="sale",
                    reference_id=sale.id,
                    performed_by=user,
                )
        sale.status = Sale.STATUS_CANCELLED
        sale.save(update_fields=["status", "updated_at"])
        CashRegisterService.record_sale_refund(sale=sale, user=user)
        return sale

    @classmethod
    def validate_cart(
        cls,
        *,
        branch: Branch,
        lines: list[dict],
        coupon_code: str | None = None,
        voucher_code: str | None = None,
    ) -> dict:
        validated_lines = []
        subtotal = Decimal("0")
        for entry in lines:
            product: Product = entry["product"]
            assert_product_sellable(product)
            variant: ProductVariant | None = entry.get("variant")
            package: ProductPackage | None = entry.get("package")
            qty = Decimal(str(entry["quantity"]))
            if package:
                stock_level = StockService.get_or_create_branch_package_stock(
                    branch=branch, product_package=package
                )
                unit_price = Decimal(str(entry.get("unit_price", product.price)))
            else:
                stock_level = StockService.get_or_create_branch_stock(
                    branch=branch, product=product, variant=variant
                )
                if variant:
                    unit_price = Decimal(str(entry.get("unit_price", variant.price)))
                else:
                    unit_price = Decimal(str(entry.get("unit_price", product.price)))
            line_total = qty * unit_price
            subtotal += line_total
            validated_lines.append(
                {
                    "product_id": str(product.id),
                    "variant_id": str(variant.id) if variant else None,
                    "package_id": str(package.id) if package else None,
                    "quantity": str(qty),
                    "unit_price": str(unit_price),
                    "line_total": str(line_total),
                    "available_stock": str(stock_level.quantity),
                    "sufficient_stock": stock_level.quantity >= qty,
                }
            )
        discount = Decimal("0")
        if coupon_code:
            _, coupon_discount = PromotionService.validate_coupon(coupon_code)
            discount += coupon_discount
        if voucher_code:
            _, voucher_discount = PromotionService.validate_voucher(
                voucher_code, subtotal
            )
            discount += voucher_discount
        return {
            "lines": validated_lines,
            "subtotal": str(subtotal),
            "discount": str(discount),
            "total": str(max(Decimal("0"), subtotal - discount)),
        }
