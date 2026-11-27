"""Branch cash register ledger synced with cash POS payments."""

from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.branch.models import Branch
from apps.inventory.models import CashRegister, CashRegisterMovement, Sale, SalePayment
from shared.db.time_bounds import local_day_bounds
from shared.responses.error_codes import ErrorCode
from shared.responses.exceptions import DomainAPIException


def _format_decimal(value: Decimal) -> str:
    text = str(value)
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


class CashRegisterService:
    @classmethod
    def get_or_create_register(cls, branch: Branch) -> CashRegister:
        register, _ = CashRegister.objects.get_or_create(branch=branch)
        return register

    @classmethod
    def get_status(cls, *, branch: Branch, movement_limit: int = 10) -> dict:
        register = cls.get_or_create_register(branch)
        movements = register.movements.select_related("sale").order_by("-created_at")[
            :movement_limit
        ]
        start, end = local_day_bounds()
        cash_sales_today = register.movements.filter(
            movement_type=CashRegisterMovement.TYPE_SALE,
            created_at__gte=start,
            created_at__lt=end,
        ).aggregate(total=Sum("amount"))["total"] or Decimal("0")
        return {
            "branch_id": str(branch.id),
            "balance": _format_decimal(register.balance),
            "opening_float": _format_decimal(register.opening_float),
            "is_open": register.is_open,
            "opened_at": register.opened_at.isoformat() if register.opened_at else None,
            "cash_sales_today": _format_decimal(Decimal(str(cash_sales_today))),
            "recent_movements": [
                cls._movement_payload(movement) for movement in movements
            ],
        }

    @classmethod
    def _movement_payload(cls, movement: CashRegisterMovement) -> dict:
        return {
            "id": str(movement.id),
            "movement_type": movement.movement_type,
            "amount": _format_decimal(movement.amount),
            "balance_after": _format_decimal(movement.balance_after),
            "note": movement.note,
            "sale_ref": movement.sale.ref_number if movement.sale_id else None,
            "created_at": movement.created_at.isoformat(),
        }

    @classmethod
    @transaction.atomic
    def open_shift(
        cls,
        *,
        branch: Branch,
        opening_float: Decimal,
        user,
    ) -> dict:
        if opening_float < 0:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Opening float cannot be negative.",
                status_code=400,
            )

        register = cls.get_or_create_register(branch)
        register = CashRegister.objects.select_for_update().get(pk=register.pk)
        if register.is_open:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Cash register is already open for this branch.",
                status_code=400,
            )

        register.balance = opening_float
        register.opening_float = opening_float
        register.is_open = True
        register.opened_at = timezone.now()
        register.opened_by = user
        register.save(
            update_fields=[
                "balance",
                "opening_float",
                "is_open",
                "opened_at",
                "opened_by",
                "updated_at",
            ]
        )

        if opening_float > 0:
            CashRegisterMovement.objects.create(
                register=register,
                movement_type=CashRegisterMovement.TYPE_OPENING,
                amount=opening_float,
                balance_after=register.balance,
                note="Shift opened",
                created_by=user,
            )

        return cls.get_status(branch=branch)

    @classmethod
    @transaction.atomic
    def record_manual_movement(
        cls,
        *,
        branch: Branch,
        movement_type: str,
        amount: Decimal,
        note: str = "",
        user,
    ) -> dict:
        if movement_type not in (
            CashRegisterMovement.TYPE_CASH_IN,
            CashRegisterMovement.TYPE_CASH_OUT,
        ):
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Invalid cash movement type.",
                status_code=400,
            )
        if amount <= 0:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Amount must be greater than zero.",
                status_code=400,
            )

        register = cls._require_open_register(branch)
        register = CashRegister.objects.select_for_update().get(pk=register.pk)

        if movement_type == CashRegisterMovement.TYPE_CASH_OUT:
            if register.balance < amount:
                raise DomainAPIException(
                    error_code=ErrorCode.VALIDATION_ERROR,
                    user_message="Insufficient drawer balance for cash out.",
                    status_code=400,
                )
            register.balance -= amount
        else:
            register.balance += amount

        register.save(update_fields=["balance", "updated_at"])
        CashRegisterMovement.objects.create(
            register=register,
            movement_type=movement_type,
            amount=amount,
            balance_after=register.balance,
            note=note.strip(),
            created_by=user,
        )
        return cls.get_status(branch=branch)

    @classmethod
    @transaction.atomic
    def record_sale_payments(
        cls,
        *,
        sale: Sale,
        payments: list[dict],
        user,
    ) -> None:
        cash_total = sum(
            Decimal(str(payment["amount"]))
            for payment in payments
            if payment.get("method") == SalePayment.METHOD_CASH
        )
        if cash_total <= 0:
            return

        register = cls.get_or_create_register(sale.branch)
        register = CashRegister.objects.select_for_update().get(pk=register.pk)
        if not register.is_open:
            register.is_open = True
            register.opened_at = timezone.now()
            register.opened_by = user
            register.save(
                update_fields=["is_open", "opened_at", "opened_by", "updated_at"]
            )

        register.balance += cash_total
        register.save(update_fields=["balance", "updated_at"])
        CashRegisterMovement.objects.create(
            register=register,
            movement_type=CashRegisterMovement.TYPE_SALE,
            amount=cash_total,
            balance_after=register.balance,
            note=f"Cash payment for {sale.ref_number}",
            sale=sale,
            created_by=user,
        )

    @classmethod
    @transaction.atomic
    def record_sale_refund(cls, *, sale: Sale, user) -> None:
        cash_total = SalePayment.objects.filter(
            sale=sale,
            method=SalePayment.METHOD_CASH,
        ).aggregate(total=Sum("amount"))["total"] or Decimal("0")
        if cash_total <= 0:
            return

        register = cls.get_or_create_register(sale.branch)
        register = CashRegister.objects.select_for_update().get(pk=register.pk)
        if not register.is_open:
            return

        if register.balance < cash_total:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Insufficient drawer balance to refund cash sale.",
                status_code=400,
            )

        register.balance -= cash_total
        register.save(update_fields=["balance", "updated_at"])
        CashRegisterMovement.objects.create(
            register=register,
            movement_type=CashRegisterMovement.TYPE_REFUND,
            amount=cash_total,
            balance_after=register.balance,
            note=f"Refund for {sale.ref_number}",
            sale=sale,
            created_by=user,
        )

    @classmethod
    def _require_open_register(cls, branch: Branch) -> CashRegister:
        register = cls.get_or_create_register(branch)
        if not register.is_open:
            raise DomainAPIException(
                error_code=ErrorCode.VALIDATION_ERROR,
                user_message="Open the cash register before recording movements.",
                status_code=400,
            )
        return register
