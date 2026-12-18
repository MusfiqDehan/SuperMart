from __future__ import annotations

from django.conf import settings
from django.db import models

from apps.branch.models import Branch
from shared.models import BaseModel

from .sales import Sale


class CashRegister(BaseModel):
    branch = models.OneToOneField(
        Branch,
        on_delete=models.CASCADE,
        related_name="cash_register",
    )
    balance = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    opening_float = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    is_open = models.BooleanField(default=False)
    opened_at = models.DateTimeField(null=True, blank=True)
    opened_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cash_registers_opened",
    )

    class Meta:
        ordering = ["branch__name"]

    def __str__(self) -> str:
        return f"Cash register · {self.branch_id}"


class CashRegisterMovement(BaseModel):
    TYPE_OPENING = "opening"
    TYPE_CASH_IN = "cash_in"
    TYPE_CASH_OUT = "cash_out"
    TYPE_SALE = "sale"
    TYPE_REFUND = "refund"
    TYPE_CHOICES = [
        (TYPE_OPENING, "Opening float"),
        (TYPE_CASH_IN, "Cash in"),
        (TYPE_CASH_OUT, "Cash out"),
        (TYPE_SALE, "Cash sale"),
        (TYPE_REFUND, "Cash refund"),
    ]

    register = models.ForeignKey(
        CashRegister,
        on_delete=models.CASCADE,
        related_name="movements",
    )
    movement_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    balance_after = models.DecimalField(max_digits=14, decimal_places=2)
    note = models.TextField(blank=True, default="")
    sale = models.ForeignKey(
        Sale,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cash_register_movements",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cash_register_movements",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["register", "movement_type", "-created_at"],
                name="idx_cash_mv_reg_type_dt",
            ),
        ]
