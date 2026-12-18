"use client";

import { useState } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { DataTableColumnDef as ColumnDef } from "@/components/dashboard/data-table";
import { toast } from "sonner";
import { platformApi } from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { useCursorPagination } from "@/lib/hooks/use-cursor-pagination";
import { PageHeader } from "@/components/dashboard/page-header";
import { DataTable } from "@/components/dashboard/data-table";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { PlatformPermissionGate } from "@/components/dashboard/permission-gate";
import { Select } from "@/components/ui/select";
import { formatDate } from "@/lib/utils/format";

export default function PlatformSubscriptionsPage() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState("");
  const pager = useCursorPagination(10);

  const { data, isLoading, isFetching, isError, error, refetch } = useQuery({
    queryKey: queryKeys.platform.subscriptions({
      status: statusFilter || undefined,
      cursor: pager.cursor,
      page_size: pager.pageSize,
    }),
    queryFn: () =>
      platformApi.listSubscriptions({
        status: statusFilter || undefined,
        cursor: pager.cursor,
        page_size: pager.pageSize,
      }),
    placeholderData: keepPreviousData,
  });

  const updateStatusMut = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      platformApi.updateSubscription(id, { status }),
    onSuccess: () => {
      toast.success("Subscription status updated.");
      queryClient.invalidateQueries({ queryKey: ["platform", "subscriptions"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Update failed."),
  });

  const columns: ColumnDef<Record<string, unknown>>[] = [
    {
      accessorKey: "tenant_name",
      header: "Tenant",
      cell: ({ row }) => (
        <span className="font-medium text-foreground">
          {String(row.original.tenant_name ?? row.original.tenant ?? "—")}
        </span>
      ),
    },
    {
      accessorKey: "package_name",
      header: "Plan",
      cell: ({ row }) => <span>{String(row.original.package_name ?? "—")}</span>,
    },
    {
      accessorKey: "billing_cycle",
      header: "Cycle",
      cell: ({ row }) => <span className="capitalize">{String(row.original.billing_cycle ?? "monthly")}</span>,
    },
    {
      accessorKey: "status",
      header: "Status",
      cell: ({ row }) => <StatusBadge status={String(row.original.status ?? "active")} />,
    },
    {
      accessorKey: "current_period_end",
      header: "Renews / Ends",
      cell: ({ row }) => (
        <span className="text-xs text-muted-foreground">
          {formatDate(row.original.current_period_end as string | undefined)}
        </span>
      ),
    },
    {
      id: "action",
      header: "Change Status",
      cell: ({ row }) => (
        <Select
          value={String(row.original.status ?? "active")}
          onChange={(e) =>
            updateStatusMut.mutate({ id: String(row.original.id), status: e.target.value })
          }
          className="h-8 w-36 text-xs"
          aria-label="Update subscription status"
        >
          <option value="active">Active</option>
          <option value="trial">Trial</option>
          <option value="suspended">Suspended</option>
          <option value="cancelled">Cancelled</option>
        </Select>
      ),
    },
  ];

  return (
    <PlatformPermissionGate moduleKey="platform.subscriptions" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Tenant Subscriptions"
          description="Monitor active renewals, trials, suspensions, and cancellations across all merchants."
        />

        <DataTable
          columns={columns}
          data={data?.items ?? []}
          loading={isLoading}
          fetching={isFetching}
          error={isError ? (error instanceof ApiError ? error.message : "Could not load subscriptions.") : null}
          onRetry={() => void refetch()}
          pagination={data?.pagination}
          onCursorChange={pager.onCursorChange}
          pageSize={pager.pageSize}
          onPageSizeChange={pager.onPageSizeChange}
          pageNumber={pager.pageNumber}
          emptyTitle="No subscriptions found"
          toolbar={
            <Select
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                pager.reset();
              }}
              className="w-44"
              aria-label="Filter subscriptions"
            >
              <option value="">All statuses</option>
              <option value="active">Active</option>
              <option value="trial">Trial</option>
              <option value="suspended">Suspended</option>
              <option value="cancelled">Cancelled</option>
            </Select>
          }
        />
      </div>
    </PlatformPermissionGate>
  );
}
