from django.urls import path
from apps.hrm.views.departments import DepartmentListCreateView, DepartmentDetailView
from apps.hrm.views.designations import DesignationListCreateView, DesignationDetailView
from apps.hrm.views.shifts import ShiftListCreateView, ShiftDetailView
from apps.hrm.views.employees import EmployeeListCreateView, EmployeeDetailView
from apps.hrm.views.leave_types import LeaveTypeListCreateView, LeaveTypeDetailView
from apps.hrm.views.leaves import (
    LeaveListCreateView,
    LeaveDetailView,
    LeaveBalanceListView,
)
from apps.hrm.views.attendance import AttendanceListCreateView, AttendanceDetailView
from apps.hrm.views.holidays import HolidayListCreateView, HolidayDetailView
from apps.hrm.views.salary import (
    SalaryListCreateView,
    SalaryDetailView,
    PayslipListView,
)

app_name = "hrm"

urlpatterns = [
    # Departments
    path("departments/", DepartmentListCreateView.as_view(), name="department-list"),
    path(
        "departments/<uuid:pk>/",
        DepartmentDetailView.as_view(),
        name="department-detail",
    ),
    # Designations
    path("designations/", DesignationListCreateView.as_view(), name="designation-list"),
    path(
        "designations/<uuid:pk>/",
        DesignationDetailView.as_view(),
        name="designation-detail",
    ),
    # Shifts
    path("shifts/", ShiftListCreateView.as_view(), name="shift-list"),
    path("shifts/<uuid:pk>/", ShiftDetailView.as_view(), name="shift-detail"),
    # Employees
    path("employees/", EmployeeListCreateView.as_view(), name="employee-list"),
    path("employees/<uuid:pk>/", EmployeeDetailView.as_view(), name="employee-detail"),
    # Leave types
    path("leave-types/", LeaveTypeListCreateView.as_view(), name="leave-type-list"),
    path(
        "leave-types/<uuid:pk>/",
        LeaveTypeDetailView.as_view(),
        name="leave-type-detail",
    ),
    # Leaves
    path("leaves/", LeaveListCreateView.as_view(), name="leave-list"),
    path("leaves/<uuid:pk>/", LeaveDetailView.as_view(), name="leave-detail"),
    path("leave-balances/", LeaveBalanceListView.as_view(), name="leave-balance-list"),
    # Attendance
    path("attendance/", AttendanceListCreateView.as_view(), name="attendance-list"),
    path(
        "attendance/<uuid:pk>/",
        AttendanceDetailView.as_view(),
        name="attendance-detail",
    ),
    # Holidays
    path("holidays/", HolidayListCreateView.as_view(), name="holiday-list"),
    path("holidays/<uuid:pk>/", HolidayDetailView.as_view(), name="holiday-detail"),
    # Salary & Payslips
    path("salary/", SalaryListCreateView.as_view(), name="salary-list"),
    path("salary/<uuid:pk>/", SalaryDetailView.as_view(), name="salary-detail"),
    path("payslips/", PayslipListView.as_view(), name="payslip-list"),
]
