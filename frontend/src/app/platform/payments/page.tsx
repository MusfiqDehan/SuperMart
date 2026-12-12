"use client";

import { useQuery } from "@tanstack/react-query";
import type { ColumnDef } from "@tanstack/react-table";
import { platformApi } from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { PageHeader } from "@/components/dashboard/page-header";
import { DataTable } from "@/components/dashboard/data-table";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { PlatformPermissionGate } from "@/components/dashboard/permission-gate";
import { formatDate, formatMoney } from "@/lib/utils/format";

export default function PlatformPaymentsPage() {
  const { data, isLoading } = useQuery({
    queryKey: queryKeys.platform.subscriptions(),
    queryFn: () => platformApi.listSubscriptions(),
  });

  const columns: ColumnDef<Record<string, unknown>>[] = [
    {
      accessorKey: "tenant_name",
      header: "Merchant",
      cell: ({ row }) => (
        <span className="font-medium text-foreground">
          {String(row.original.tenant_name ?? "—")}
        </span>
      ),
    },
    {
      accessorKey: "package_name",
      header: "Plan",
      cell: ({ row }) => String(row.original.package_name ?? "—"),
    },
    {
      accessorKey: "amount",
      header: "Price",
      cell: ({ row }) =>
        formatMoney(
          Number(row.original.amount ?? row.original.price ?? 0),
          String(row.original.currency ?? "USD")
        ),
    },
    {
      accessorKey: "status",
      header: "Status",
      cell: ({ row }) => <StatusBadge status={String(row.original.status ?? "active")} />,
    },
    {
      accessorKey: "created_at",
      header: "Date",
      cell: ({ row }) => (
        <span className="text-xs text-muted-foreground">
          {formatDate(row.original.created_at as string | undefined)}
        </span>
      ),
    },
  ];

  return (
    <PlatformPermissionGate moduleKey="platform.invoices" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Platform Payments"
          description="Subscription payment records and recurring billing ledger across all tenants."
        />
        <DataTable
          columns={columns}
          data={data?.items ?? []}
          loading={isLoading}
          emptyTitle="No payment transactions yet"
        />
      </div>
    </PlatformPermissionGate>
  );
}
