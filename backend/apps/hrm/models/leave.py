from django.db import models
from shared.models import BaseModel


class Leave(BaseModel):
    STATUS_APPLIED = "applied"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_APPLIED, "Applied"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    DAY_TYPE_FULL = "full_day"
    DAY_TYPE_HALF = "half_day"
    DAY_TYPE_CHOICES = [
        (DAY_TYPE_FULL, "Full Day"),
        (DAY_TYPE_HALF, "Half Day"),
    ]

    employee = models.ForeignKey(
        "hrm.Employee",
        on_delete=models.CASCADE,
        related_name="leaves",
    )
    leave_type = models.ForeignKey(
        "hrm.LeaveType",
        on_delete=models.PROTECT,
        related_name="leaves",
    )
    from_date = models.DateField()
    to_date = models.DateField()
    from_type = models.CharField(
        max_length=10, choices=DAY_TYPE_CHOICES, default=DAY_TYPE_FULL
    )
    to_type = models.CharField(
        max_length=10, choices=DAY_TYPE_CHOICES, default=DAY_TYPE_FULL
    )
    reason = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_APPLIED
    )
    rejection_reason = models.TextField(blank=True, default="")
    approved_by = models.ForeignKey(
        "hrm.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_leaves",
    )

    class Meta:
        ordering = ["-from_date"]
        indexes = [
            models.Index(fields=["employee", "status"], name="idx_hrm_leave_emp_st"),
            models.Index(fields=["from_date"], name="idx_hrm_leave_from_dt"),
        ]

    def __str__(self) -> str:
        return f"{self.employee} - {self.leave_type} ({self.from_date})"


class LeaveBalance(BaseModel):
    employee = models.ForeignKey(
        "hrm.Employee",
        on_delete=models.CASCADE,
        related_name="leave_balances",
    )
    leave_type = models.ForeignKey(
        "hrm.LeaveType",
        on_delete=models.CASCADE,
        related_name="leave_balances",
    )
    year = models.PositiveIntegerField()
    allocated_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    used_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)

    class Meta:
        unique_together = [("employee", "leave_type", "year")]
        ordering = ["-year"]

    @property
    def remaining_days(self):
        return self.allocated_days - self.used_days

    def __str__(self) -> str:
        return f"{self.employee} - {self.leave_type} ({self.year})"
