from django.contrib import admin
from apps.hrm.models import (
    Department,
    Designation,
    Shift,
    Employee,
    LeaveType,
    Leave,
    LeaveBalance,
    Attendance,
    Holiday,
    EmployeeSalary,
    Payslip,
)

admin.site.register(Department)
admin.site.register(Designation)
admin.site.register(Shift)
admin.site.register(Employee)
admin.site.register(LeaveType)
admin.site.register(Leave)
admin.site.register(LeaveBalance)
admin.site.register(Attendance)
admin.site.register(Holiday)
admin.site.register(EmployeeSalary)
admin.site.register(Payslip)
