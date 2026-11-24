from django.conf import settings
from django.db import models
from shared.models import BaseModel


class Employee(BaseModel):
    STATUS_ACTIVE = "active"
    STATUS_INACTIVE = "inactive"
    STATUS_ON_LEAVE = "on_leave"
    STATUS_TERMINATED = "terminated"
    STATUS_CHOICES = [
        (STATUS_ACTIVE, "Active"),
        (STATUS_INACTIVE, "Inactive"),
        (STATUS_ON_LEAVE, "On Leave"),
        (STATUS_TERMINATED, "Terminated"),
    ]

    GENDER_CHOICES = [
        ("male", "Male"),
        ("female", "Female"),
        ("other", "Other"),
    ]

    BLOOD_GROUP_CHOICES = [
        ("A+", "A+"),
        ("A-", "A-"),
        ("B+", "B+"),
        ("B-", "B-"),
        ("O+", "O+"),
        ("O-", "O-"),
        ("AB+", "AB+"),
        ("AB-", "AB-"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employee_profile",
    )
    employee_code = models.CharField(max_length=50, unique=True)
    full_name = models.CharField(max_length=255)
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=20, blank=True, default="")

    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(
        max_length=10, choices=GENDER_CHOICES, blank=True, default=""
    )
    blood_group = models.CharField(
        max_length=5, choices=BLOOD_GROUP_CHOICES, blank=True, default=""
    )
    nationality = models.CharField(max_length=100, blank=True, default="")

    address = models.TextField(blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    state = models.CharField(max_length=100, blank=True, default="")
    country = models.CharField(max_length=100, blank=True, default="")

    department = models.ForeignKey(
        "hrm.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    # The single branch FK the whole HRM graph hangs off: EmployeeSalary, Payslip,
    # Attendance, Leave and LeaveBalance all reach a branch through
    # `employee__branch_id`, so scoping one column scopes all of them. HRM had no
    # branch dimension at all, so anyone with `payroll:view` could read every
    # branch's payroll and PII.
    branch = models.ForeignKey(
        "branch.Branch",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="employees",
    )
    designation = models.ForeignKey(
        "hrm.Designation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    shift = models.ForeignKey(
        "hrm.Shift",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    manager = models.ForeignKey(
        "hrm.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="subordinates",
    )

    joining_date = models.DateField()
    resignation_date = models.DateField(null=True, blank=True)

    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_ACTIVE
    )

    class Meta:
        ordering = ["full_name"]
        indexes = [
            models.Index(fields=["employee_code"], name="idx_hrm_emp_code"),
            models.Index(fields=["status"], name="idx_hrm_emp_status"),
            models.Index(fields=["department"], name="idx_hrm_emp_dept"),
            models.Index(fields=["branch"], name="idx_hrm_emp_branch"),
        ]

    def __str__(self) -> str:
        return f"{self.full_name} ({self.employee_code})"
