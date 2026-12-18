from decimal import Decimal

from django.db import models
from shared.models import BaseModel


class EmployeeSalary(BaseModel):
    STATUS_PAID = "paid"
    STATUS_PENDING = "pending"
    STATUS_CHOICES = [
        (STATUS_PAID, "Paid"),
        (STATUS_PENDING, "Pending"),
    ]

    employee = models.ForeignKey(
        "hrm.Employee",
        on_delete=models.CASCADE,
        related_name="salaries",
    )
    month = models.PositiveSmallIntegerField()
    year = models.PositiveIntegerField()
    basic_salary = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0")
    )
    allowances = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0")
    )
    deductions = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0")
    )
    gross_salary = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0")
    )
    net_salary = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0")
    )
    payment_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        unique_together = [("employee", "month", "year")]
        ordering = ["-year", "-month"]
        indexes = [
            models.Index(fields=["year", "month", "status"], name="idx_hrm_sal_ym_status"),
        ]

    def __str__(self) -> str:
        return f"{self.employee} - {self.month}/{self.year}"


class Payslip(BaseModel):
    salary = models.OneToOneField(
        EmployeeSalary,
        on_delete=models.CASCADE,
        related_name="payslip",
    )
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-generated_at"]

    def __str__(self) -> str:
        return f"Payslip: {self.salary}"
