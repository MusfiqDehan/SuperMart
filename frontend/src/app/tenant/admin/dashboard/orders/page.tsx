"use client";

import { useState } from "react";
import Link from "next/link";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import type { ColumnDef } from "@tanstack/react-table";
import { toast } from "sonner";
import { Download, ExternalLink } from "lucide-react";
import { ordersApi } from "@/lib/api/modules/orders.api";
import { queryKeys } from "@/lib/api/query-keys";
import { useCursorPagination } from "@/lib/hooks/use-cursor-pagination";
import { PageHeader } from "@/components/dashboard/page-header";
import { DataTable } from "@/components/dashboard/data-table";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { formatDateTime, formatMoney } from "@/lib/utils/format";

export default function TenantOrdersPage() {
  const [channel, setChannel] = useState<"online" | "pos">("online");
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const pager = useCursorPagination(10);

  const { data: onlineOrders, isLoading: onlineLoading, isFetching: onlineFetching } = useQuery({
    queryKey: queryKeys.ecommerce.adminOrders({
      status: statusFilter,
      search,
      cursor: pager.cursor,
      page_size: pager.pageSize,
    }),
    queryFn: () =>
      ordersApi.listOnlineOrders({
        status: statusFilter || undefined,
        search: search || undefined,
        cursor: pager.cursor,
        page_size: pager.pageSize,
      }),
    enabled: channel === "online",
    placeholderData: keepPreviousData,
  });

  const { data: posOrders, isLoading: posLoading, isFetching: posFetching } = useQuery({
    queryKey: queryKeys.pos.orders({
      search,
      cursor: pager.cursor,
      page_size: pager.pageSize,
    }),
    queryFn: () =>
      ordersApi.listPosOrders({
        search: search || undefined,
        cursor: pager.cursor,
        page_size: pager.pageSize,
      }),
    enabled: channel === "pos",
    placeholderData: keepPreviousData,
  });

  const onlineCols: ColumnDef<Record<string, unknown>>[] = [
    {
      accessorKey: "order_number",
      header: "Order #",
      cell: ({ row }) => (
        <Link
          href={`/dashboard/orders/${String(row.original.id)}`}
          className="font-mono font-semibold text-primary hover:underline"
        >
          {String(row.original.order_number ?? row.original.id)}
        </Link>
      ),
    },
    {
      accessorKey: "customer_name",
      header: "Customer",
      cell: ({ row }) => (
        <div>
          <p className="font-medium text-foreground">
            {String(row.original.customer_name ?? "Guest")}
          </p>
          <p className="text-xs text-muted-foreground">
            {String(row.original.customer_email ?? row.original.customer_phone ?? "")}
          </p>
        </div>
      ),
    },
    {
      accessorKey: "status",
      header: "Order Status",
      cell: ({ row }) => <StatusBadge status={String(row.original.status ?? "pending")} />,
    },
    {
      accessorKey: "payment_status",
      header: "Payment",
      cell: ({ row }) => (
        <StatusBadge status={String(row.original.payment_status ?? "unpaid")} />
      ),
    },
    {
      accessorKey: "grand_total",
      header: "Total",
      cell: ({ row }) => (
        <span className="font-mono font-semibold">
          {formatMoney(Number(row.original.grand_total ?? row.original.total ?? 0))}
        </span>
      ),
    },
    {
      accessorKey: "created_at",
      header: "Placed",
      cell: ({ row }) => (
        <span className="text-xs text-muted-foreground">
          {formatDateTime(row.original.created_at as string | undefined)}
        </span>
      ),
    },
    {
      id: "actions",
      header: "",
      cell: ({ row }) => (
        <div className="flex items-center justify-end gap-1">
          <Button
            size="icon"
            variant="ghost"
            title="Download PDF Invoice"
            onClick={() =>
              ordersApi
                .downloadOnlineInvoice(
                  String(row.original.id),
                  String(row.original.order_number ?? "")
                )
                .catch(() => toast.error("Could not download invoice."))
            }
          >
            <Download className="h-4 w-4" />
          </Button>
          <Link href={`/dashboard/orders/${String(row.original.id)}`}>
            <Button size="sm" variant="ghost" className="gap-1">
              Details <ExternalLink className="h-3.5 w-3.5" />
            </Button>
          </Link>
        </div>
      ),
    },
  ];

  const posCols: ColumnDef<Record<string, unknown>>[] = [
    {
      accessorKey: "order_number",
      header: "Receipt #",
      cell: ({ row }) => (
        <span className="font-mono font-semibold">
          {String(row.original.order_number ?? row.original.invoice_number ?? row.original.id)}
        </span>
      ),
    },
    {
      accessorKey: "status",
      header: "Status",
      cell: ({ row }) => <StatusBadge status={String(row.original.status ?? "completed")} />,
    },
    {
      accessorKey: "total_amount",
      header: "Total",
      cell: ({ row }) => (
        <span className="font-mono font-semibold">
          {formatMoney(Number(row.original.total_amount ?? row.original.grand_total ?? 0))}
        </span>
      ),
    },
    {
      accessorKey: "created_at",
      header: "Time",
      cell: ({ row }) => (
        <span className="text-xs text-muted-foreground">
          {formatDateTime(row.original.created_at as string | undefined)}
        </span>
      ),
    },
  ];

  return (
    <TenantPermissionGate feature={["ecommerce_orders", "pos_orders"]} level="view">
      <div className="space-y-6">
        <PageHeader
          title="Orders"
          description="Unified fulfillment queue across online storefront orders and in-store POS receipts."
        />

        <div className="flex flex-wrap items-center gap-2">
          <Button
            size="sm"
            variant={channel === "online" ? "default" : "outline"}
            onClick={() => {
              setChannel("online");
              pager.reset();
            }}
          >
            Online Storefront Orders
          </Button>
          <Button
            size="sm"
            variant={channel === "pos" ? "default" : "outline"}
            onClick={() => {
              setChannel("pos");
              pager.reset();
            }}
          >
            In-Store POS Orders
          </Button>
        </div>

        <DataTable
          columns={channel === "online" ? onlineCols : posCols}
          data={channel === "online" ? onlineOrders?.items ?? [] : posOrders?.items ?? []}
          loading={channel === "online" ? onlineLoading : posLoading}
          fetching={channel === "online" ? onlineFetching : posFetching}
          pagination={channel === "online" ? onlineOrders?.pagination : posOrders?.pagination}
          onCursorChange={
            (channel === "online" ? onlineOrders?.pagination : posOrders?.pagination)
              ? pager.onCursorChange
              : undefined
          }
          pageSize={pager.pageSize}
          onPageSizeChange={
            (channel === "online" ? onlineOrders?.pagination : posOrders?.pagination)
              ? pager.onPageSizeChange
              : undefined
          }
          pageNumber={pager.pageNumber}
          searchValue={search}
          onSearchChange={(val) => {
            setSearch(val);
            pager.reset();
          }}
          searchPlaceholder="Search by order number or customer..."
          emptyTitle="No orders found"
          toolbar={
            channel === "online" ? (
              <Select
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  pager.reset();
                }}
                className="w-40"
              >
                <option value="">All statuses</option>
                <option value="pending">Pending</option>
                <option value="confirmed">Confirmed</option>
                <option value="processing">Processing</option>
                <option value="shipped">Shipped</option>
                <option value="delivered">Delivered</option>
                <option value="cancelled">Cancelled</option>
              </Select>
            ) : null
          }
        />
      </div>
    </TenantPermissionGate>
  );
}
