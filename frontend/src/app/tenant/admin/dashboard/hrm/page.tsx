"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { DataTableColumnDef as ColumnDef } from "@/components/dashboard/data-table";
import { toast } from "sonner";
import { Check, X } from "lucide-react";
import { API } from "@/lib/api/endpoints";
import { hrmApi, type HrmResourceKey } from "@/lib/api/modules/hrm.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { SimpleResourcePage } from "@/components/tenant/simple-resource-page";
import { PageHeader } from "@/components/dashboard/page-header";
import { DataTable } from "@/components/dashboard/data-table";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Button } from "@/components/ui/button";

const HRM_TABS: Array<{ key: HrmResourceKey; label: string }> = [
  { key: "employees", label: "Employees" },
  { key: "departments", label: "Departments" },
  { key: "designations", label: "Designations" },
  { key: "shifts", label: "Shifts" },
  { key: "leaves", label: "Leaves" },
  { key: "attendance", label: "Attendance" },
  { key: "holidays", label: "Holidays" },
  { key: "salary", label: "Payroll" },
];

export default function TenantHrmPage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<HrmResourceKey>("employees");

  const { data: leavesData, isLoading: leavesLoading } = useQuery({
    queryKey: queryKeys.hrm.resource("leaves"),
    queryFn: () => hrmApi.list("leaves"),
    enabled: tab === "leaves",
  });

  const leaveMut = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "approve" | "reject" | "cancel" }) =>
      hrmApi.leaveAction(id, action),
    onSuccess: () => {
      toast.success("Leave request updated.");
      queryClient.invalidateQueries({ queryKey: queryKeys.hrm.resource("leaves") });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Action failed."),
  });

  const leaveCols: ColumnDef<Record<string, unknown>>[] = [
    {
      accessorKey: "employee_name",
      header: "Employee",
      cell: ({ row }) => String(row.original.employee_name ?? row.original.employee ?? "—"),
    },
    {
      accessorKey: "from_date",
      header: "Dates",
      cell: ({ row }) => `${String(row.original.from_date ?? "")} → ${String(row.original.to_date ?? "")}`,
    },
    {
      accessorKey: "status",
      header: "Status",
      cell: ({ row }) => <StatusBadge status={String(row.original.status ?? "applied")} />,
    },
    {
      id: "actions",
      header: "",
      cell: ({ row }) => {
        const st = String(row.original.status ?? "");
        return st === "applied" ? (
          <div className="flex justify-end gap-1">
            <Button
              size="sm"
              variant="outline"
              onClick={() => leaveMut.mutate({ id: String(row.original.id), action: "approve" })}
              className="gap-1"
            >
              <Check className="h-3.5 w-3.5 text-success" /> Approve
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => leaveMut.mutate({ id: String(row.original.id), action: "reject" })}
              className="gap-1 text-destructive"
            >
              <X className="h-3.5 w-3.5" /> Reject
            </Button>
          </div>
        ) : null;
      },
    },
  ];

  return (
    <TenantPermissionGate
      feature={[
        "employees",
        "departments",
        "designations",
        "shifts",
        "attendance",
        "leaves",
        "holidays",
        "payroll",
      ]}
      level="view"
    >
      <div className="space-y-4">
        <div className="flex flex-wrap gap-1.5">
          {HRM_TABS.map((t) => (
            <Button
              key={t.key}
              size="sm"
              variant={tab === t.key ? "default" : "outline"}
              onClick={() => setTab(t.key)}
            >
              {t.label}
            </Button>
          ))}
        </div>

        {tab === "leaves" ? (
          <div className="space-y-6">
            <PageHeader
              title="Leave Requests"
              description="Approve, reject, or cancel staff leave requests with automatic leave balance accounting."
            />
            <DataTable
              columns={leaveCols}
              data={leavesData?.items ?? []}
              loading={leavesLoading}
              emptyTitle="No leave requests submitted"
            />
          </div>
        ) : tab === "employees" ? (
          <SimpleResourcePage
            title="Employees"
            description="Store personnel roster, contact details, and branch assignments."
            endpoint={API.hrm.employees}
            queryKey={queryKeys.hrm.resource("employees")}
            createLabel="Add Employee"
            fields={[
              { name: "employee_code", label: "Employee Code", required: true, placeholder: "EMP-001" },
              { name: "full_name", label: "Full Name", required: true },
              { name: "email", label: "Email", type: "email" },
              { name: "phone", label: "Phone" },
            ]}
          />
        ) : tab === "departments" ? (
          <SimpleResourcePage
            title="Departments"
            description="Retail departments such as Fresh Produce, Checkout, Logistics."
            endpoint={API.hrm.departments}
            queryKey={queryKeys.hrm.resource("departments")}
            createLabel="Add Department"
            fields={[
              { name: "name", label: "Department Name", required: true },
              { name: "description", label: "Description" },
            ]}
          />
        ) : tab === "designations" ? (
          <SimpleResourcePage
            title="Designations"
            description="Job titles across branches and fulfillment centers."
            endpoint={API.hrm.designations}
            queryKey={queryKeys.hrm.resource("designations")}
            createLabel="Add Designation"
            fields={[
              { name: "name", label: "Title", required: true, placeholder: "Shift Supervisor" },
              { name: "description", label: "Description" },
            ]}
          />
        ) : tab === "shifts" ? (
          <SimpleResourcePage
            title="Shifts"
            description="Opening, mid-day, and closing retail shifts."
            endpoint={API.hrm.shifts}
            queryKey={queryKeys.hrm.resource("shifts")}
            createLabel="Add Shift"
            fields={[
              { name: "name", label: "Shift Name", required: true, placeholder: "Morning Shift" },
              { name: "start_time", label: "Start Time", type: "time", required: true, defaultValue: "08:00" },
              { name: "end_time", label: "End Time", type: "time", required: true, defaultValue: "16:00" },
            ]}
          />
        ) : tab === "holidays" ? (
          <SimpleResourcePage
            title="Holidays"
            description="Store holiday calendar and statutory observances."
            endpoint={API.hrm.holidays}
            queryKey={queryKeys.hrm.resource("holidays")}
            createLabel="Add Holiday"
            fields={[
              { name: "name", label: "Holiday Name", required: true },
              { name: "date", label: "Date", type: "date", required: true, placeholder: "Select holiday date" },
            ]}
          />
        ) : (
          <SimpleResourcePage
            title={tab === "attendance" ? "Attendance Logs" : "Monthly Payroll"}
            description={
              tab === "attendance"
                ? "Daily check-in and check-out records."
                : "Monthly employee salary records and net pay calculations."
            }
            endpoint={API.hrm[tab]}
            queryKey={queryKeys.hrm.resource(tab)}
            createLabel={tab === "attendance" ? "Log Attendance" : "Add Salary Record"}
            allowDelete={false}
            fields={
              tab === "attendance"
                ? [
                    { name: "date", label: "Date", type: "date", required: true },
                    {
                      name: "status",
                      label: "Status",
                      type: "select",
                      defaultValue: "present",
                      options: [
                        { value: "present", label: "Present" },
                        { value: "late", label: "Late" },
                        { value: "half_day", label: "Half Day" },
                        { value: "absent", label: "Absent" },
                        { value: "on_leave", label: "On Leave" },
                      ],
                    },
                  ]
                : [
                    { name: "month", label: "Month (1-12)", type: "number", required: true, defaultValue: "12" },
                    { name: "year", label: "Year", type: "number", required: true, defaultValue: "2026" },
                    { name: "basic_salary", label: "Basic Salary", type: "number", required: true, defaultValue: "1000" },
                  ]
            }
          />
        )}
      </div>
    </TenantPermissionGate>
  );
}
