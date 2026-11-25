"""Shared base for branch-scoped HRM views.

HRM had no branch dimension at all: `Employee` carried no branch, so a user
with `payroll:view` could list every branch's payroll, payslips, attendance and
employee PII. `Employee.branch` is now the single FK the rest of the graph hangs
off, so scoping this one column scopes every HRM record that reaches an
employee.

`Department`, `Designation`, `Shift`, `Holiday` and `LeaveType` are tenant-wide
configuration rather than branch records and are deliberately NOT scoped.
"""

from shared.tenancy.helpers import scope_queryset_by_branch_access
from shared.views import ModelCRUDView


class BranchScopedHrmView(ModelCRUDView):
    """Restrict an HRM queryset to the branches the caller may see.

    Subclasses set ``branch_field`` when the path to a branch differs — payslips
    reach their employee through ``salary``.
    """

    branch_field = "employee__branch_id"

    def get_queryset(self):
        return scope_queryset_by_branch_access(
            super().get_queryset(),
            self.request.user,
            branch_field=self.branch_field,
            branch_filter_id=self.request.query_params.get("branch"),
        )
