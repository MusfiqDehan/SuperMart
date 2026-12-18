"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { DataTableColumnDef as ColumnDef } from "@/components/dashboard/data-table";
import { toast } from "sonner";
import { Check, Download, Search, X } from "lucide-react";
import { platformApi } from "@/lib/api/modules/platform.api";
import { ApiError } from "@/lib/api/errors";
import { usePlatformAccess } from "@/lib/auth/use-platform-access";
import { PageHeader } from "@/components/dashboard/page-header";
import { DataTable } from "@/components/dashboard/data-table";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { PlatformPermissionGate } from "@/components/dashboard/permission-gate";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { formatDate, formatMoney } from "@/lib/utils/format";

const GATEWAY_LABELS: Record<string, string> = {
  stripe: "Stripe",
  sslcommerz: "SSLCommerz",
  bkash_merchant: "bKash Merchant",
  bkash_personal: "bKash Personal",
  manual: "Manual / Free",
};

export default function PlatformPaymentsPage() {
  const queryClient = useQueryClient();
  const { can } = usePlatformAccess();
  const canEditBilling = can("platform.billing", "edit");

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [gatewayFilter, setGatewayFilter] = useState("");
  const [page, setPage] = useState(1);

  const { data, isLoading, isFetching, isError, error, refetch } = useQuery({
    queryKey: [
      "platform",
      "subscription-invoices",
      { search, statusFilter, gatewayFilter, page },
    ],
    queryFn: () =>
      platformApi.listSubscriptionInvoices({
        search: search.trim() || undefined,
        status: statusFilter || undefined,
        gateway_slug: gatewayFilter || undefined,
        page,
        page_size: 20,
      }),
  });

  const reviewMut = useMutation({
    mutationFn: ({
      id,
      status,
      note,
    }: {
      id: string;
      status: "success" | "failed";
      note?: string;
    }) =>
      platformApi.updateSubscriptionInvoice(id, {
        status,
        reference_note: note,
      }),
    onSuccess: (_, vars) => {
      toast.success(
        vars.status === "success"
          ? "Payment approved and tenant subscription activated!"
          : "Payment marked as failed."
      );
      queryClient.invalidateQueries({ queryKey: ["platform", "subscription-invoices"] });
      queryClient.invalidateQueries({ queryKey: ["platform", "subscriptions"] });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not update invoice."),
  });

  const stats = data?.stats;
  const pagination = data?.pagination;

  const columns: ColumnDef<Record<string, unknown>>[] = [
    {
      accessorKey: "tran_id",
      header: "Transaction / Tenant",
      cell: ({ row }) => {
        const mp = row.original.manual_payment as
          | { sender_number?: string; trx_id?: string }
          | null
          | undefined;
        return (
          <div className="space-y-0.5">
            <p className="font-medium text-foreground">
              {String(row.original.tenant_name ?? "—")}
            </p>
            <p className="font-mono text-[11px] text-muted-foreground">
              {String(row.original.tran_id ?? "—")}
            </p>
            {mp?.trx_id ? (
              <p className="text-[11px] text-pink-600 dark:text-pink-400">
                bKash {mp.sender_number} · TrxID:{" "}
                <span className="font-mono font-semibold">{mp.trx_id}</span>
              </p>
            ) : null}
          </div>
        );
      },
    },
    {
      accessorKey: "package_slug",
      header: "Plan & Cycle",
      cell: ({ row }) => (
        <div className="text-xs">
          <p className="font-medium capitalize text-foreground">
            {String(row.original.package_slug ?? "—")}
          </p>
          <p className="capitalize text-muted-foreground">
            {String(row.original.billing_cycle ?? "monthly")}
          </p>
        </div>
      ),
    },
    {
      accessorKey: "gateway_slug",
      header: "Gateway",
      cell: ({ row }) => {
        const slug = String(row.original.gateway_slug ?? "");
        return (
          <span className="inline-flex rounded-md border border-border bg-surface-subtle px-2 py-0.5 text-xs font-medium text-foreground">
            {GATEWAY_LABELS[slug] ?? (slug || "—")}
          </span>
        );
      },
    },
    {
      accessorKey: "amount",
      header: "Amount",
      cell: ({ row }) => (
        <span className="font-mono font-semibold text-foreground">
          {formatMoney(
            Number(row.original.amount ?? 0),
            String(row.original.currency ?? "USD")
          )}
        </span>
      ),
    },
    {
      accessorKey: "status",
      header: "Status",
      cell: ({ row }) => (
        <StatusBadge status={String(row.original.status ?? "pending")} />
      ),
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
    {
      id: "actions",
      header: "Actions",
      cell: ({ row }) => {
        const id = String(row.original.id);
        const tranId = String(row.original.tran_id ?? "");
        const invStatus = String(row.original.status ?? "");
        const gatewaySlug = String(row.original.gateway_slug ?? "");
        const canReviewManual =
          canEditBilling &&
          invStatus === "pending" &&
          (gatewaySlug === "bkash_personal" || gatewaySlug === "manual");
        return (
          <div className="flex items-center gap-1.5">
            {canReviewManual ? (
              <>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={reviewMut.isPending}
                  onClick={() =>
                    reviewMut.mutate({
                      id,
                      status: "success",
                      note: "Verified by Platform Admin",
                    })
                  }
                  className="h-7 gap-1 border-success/40 px-2 text-xs text-success hover:bg-success/10"
                >
                  <Check className="h-3.5 w-3.5" /> Approve
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={reviewMut.isPending}
                  onClick={() =>
                    reviewMut.mutate({
                      id,
                      status: "failed",
                      note: "Rejected by Platform Admin",
                    })
                  }
                  className="h-7 gap-1 border-destructive/40 px-2 text-xs text-destructive hover:bg-destructive/10"
                >
                  <X className="h-3.5 w-3.5" /> Reject
                </Button>
              </>
            ) : null}
            <Button
              size="icon"
              variant="ghost"
              className="h-7 w-7"
              onClick={() => platformApi.downloadSubscriptionInvoicePdf(id, tranId)}
              aria-label="Download invoice PDF"
            >
              <Download className="h-3.5 w-3.5" />
            </Button>
          </div>
        );
      },
    },
  ];

  return (
    <PlatformPermissionGate moduleKey="platform.billing" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Platform Payments & Invoices"
          description="SaaS subscription payment ledger across Stripe, SSLCommerz, bKash Merchant, and bKash Personal (with manual TrxID verification)."
        />

        {stats ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardContent className="p-4">
                <p className="text-xs text-muted-foreground">Total Collected Revenue</p>
                <p className="mt-1 font-heading text-2xl font-bold text-foreground">
                  {formatMoney(Number(stats.total_revenue ?? 0))}
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4">
                <p className="text-xs text-muted-foreground">Successful Payments</p>
                <p className="mt-1 font-heading text-2xl font-bold text-success">
                  {stats.successful_payments ?? 0}
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4">
                <p className="text-xs text-muted-foreground">Pending / Awaiting Review</p>
                <p className="mt-1 font-heading text-2xl font-bold text-warning">
                  {stats.pending_payments ?? 0}
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4">
                <p className="text-xs text-muted-foreground">Failed Payments</p>
                <p className="mt-1 font-heading text-2xl font-bold text-destructive">
                  {stats.failed_payments ?? 0}
                </p>
              </CardContent>
            </Card>
          </div>
        ) : null}

        <DataTable
          columns={columns}
          data={data?.items ?? []}
          loading={isLoading}
          fetching={isFetching}
          error={
            isError
              ? error instanceof ApiError
                ? error.message
                : "Could not load payment invoices."
              : null
          }
          onRetry={() => void refetch()}
          emptyTitle="No subscription payment invoices yet"
          toolbar={
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative w-56">
                <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
                <Input
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value);
                    setPage(1);
                  }}
                  placeholder="Search tenant, tran_id..."
                  className="pl-8"
                />
              </div>
              <Select
                value={gatewayFilter}
                onChange={(e) => {
                  setGatewayFilter(e.target.value);
                  setPage(1);
                }}
                className="w-44"
                aria-label="Filter by payment gateway"
              >
                <option value="">All gateways</option>
                <option value="stripe">Stripe</option>
                <option value="sslcommerz">SSLCommerz</option>
                <option value="bkash_merchant">bKash Merchant</option>
                <option value="bkash_personal">bKash Personal</option>
                <option value="manual">Manual / Trial</option>
              </Select>
              <Select
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(1);
                }}
                className="w-40"
                aria-label="Filter by invoice status"
              >
                <option value="">All statuses</option>
                <option value="success">Success</option>
                <option value="pending">Pending</option>
                <option value="failed">Failed</option>
                <option value="cancelled">Cancelled</option>
              </Select>
            </div>
          }
        />

        {pagination && pagination.total_pages > 1 ? (
          <div className="flex items-center justify-between text-xs text-muted-foreground">
            <span>
              Page {pagination.page} of {pagination.total_pages} ({pagination.count} invoices)
            </span>
            <div className="flex items-center gap-2">
              <Button
                size="sm"
                variant="outline"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Previous
              </Button>
              <Button
                size="sm"
                variant="outline"
                disabled={page >= pagination.total_pages}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
              </Button>
            </div>
          </div>
        ) : null}
      </div>
    </PlatformPermissionGate>
  );
}
