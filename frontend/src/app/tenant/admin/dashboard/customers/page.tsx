"use client";

import { useState } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { DataTableColumnDef as ColumnDef } from "@/components/dashboard/data-table";
import { toast } from "sonner";
import { Check, ShieldCheck, X } from "lucide-react";
import { customersApi } from "@/lib/api/modules/customers.api";
import { queryKeys } from "@/lib/api/query-keys";
import { useCursorPagination } from "@/lib/hooks/use-cursor-pagination";
import {
  SteadFastFraudCheckModal,
  useSteadFastFraudCheckReady,
} from "@/components/integrations/steadfast-fraud-check";
import { PageHeader } from "@/components/dashboard/page-header";
import { DataTable } from "@/components/dashboard/data-table";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Button } from "@/components/ui/button";
import { formatDate } from "@/lib/utils/format";

export default function TenantCustomersPage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"storefront" | "pos" | "reviews">("storefront");
  const [search, setSearch] = useState("");
  const [fraudModalOpen, setFraudModalOpen] = useState(false);
  const [fraudPhone, setFraudPhone] = useState("");
  const steadfastFraudReady = useSteadFastFraudCheckReady();
  const pager = useCursorPagination(10);

  const { data: sfCustomers, isLoading: sfLoading, isFetching: sfFetching } = useQuery({
    queryKey: queryKeys.ecommerce.adminCustomers({ search, cursor: pager.cursor, page_size: pager.pageSize }),
    queryFn: () =>
      customersApi.listStorefrontCustomers({
        search: search || undefined,
        cursor: pager.cursor,
        page_size: pager.pageSize,
      }),
    enabled: tab === "storefront",
    placeholderData: keepPreviousData,
  });
  const { data: posCustomers, isLoading: posLoading, isFetching: posFetching } = useQuery({
    queryKey: queryKeys.inventory.customers({ search, cursor: pager.cursor, page_size: pager.pageSize }),
    queryFn: () =>
      customersApi.listPosCustomers({
        search: search || undefined,
        cursor: pager.cursor,
        page_size: pager.pageSize,
      }),
    enabled: tab === "pos",
    placeholderData: keepPreviousData,
  });
  const { data: reviews, isLoading: revLoading, isFetching: revFetching } = useQuery({
    queryKey: queryKeys.ecommerce.adminReviews(),
    queryFn: () => customersApi.listReviews(),
    enabled: tab === "reviews",
  });

  const moderateMut = useMutation({
    mutationFn: ({ id, is_approved }: { id: string; is_approved: boolean }) =>
      customersApi.moderateReview(id, { is_approved }),
    onSuccess: () => {
      toast.success("Review status updated.");
      queryClient.invalidateQueries({ queryKey: ["ecommerce", "admin", "reviews"] });
    },
  });

  const customerCols: ColumnDef<Record<string, unknown>>[] = [
    {
      accessorKey: "full_name",
      header: "Customer",
      cell: ({ row }) => (
        <div>
          <p className="font-medium text-foreground">
            {String(row.original.full_name ?? row.original.name ?? "Customer")}
          </p>
          <p className="text-xs text-muted-foreground">{String(row.original.email ?? "")}</p>
        </div>
      ),
    },
    {
      accessorKey: "phone",
      header: "Phone",
      cell: ({ row }) => String(row.original.phone ?? "—"),
    },
    {
      accessorKey: "created_at",
      header: "Joined",
      cell: ({ row }) => (
        <span className="text-xs text-muted-foreground">
          {formatDate(row.original.created_at as string | undefined)}
        </span>
      ),
    },
    ...(steadfastFraudReady
      ? [
          {
            id: "fraud_check",
            header: "",
            cell: ({ row }) => {
              const phone = String(row.original.phone ?? "").trim();
              if (!phone) return null;
              return (
                <div className="flex justify-end">
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => {
                      setFraudPhone(phone);
                      setFraudModalOpen(true);
                    }}
                    className="gap-1.5 text-xs text-primary"
                  >
                    <ShieldCheck className="h-3.5 w-3.5" /> Fraud Check
                  </Button>
                </div>
              );
            },
          } satisfies ColumnDef<Record<string, unknown>>,
        ]
      : []),
  ];

  const reviewCols: ColumnDef<Record<string, unknown>>[] = [
    {
      accessorKey: "product_name",
      header: "Product",
      cell: ({ row }) => String(row.original.product_name ?? row.original.product ?? "—"),
    },
    {
      accessorKey: "rating",
      header: "Rating",
      cell: ({ row }) => `${String(row.original.rating ?? 5)} / 5`,
    },
    {
      accessorKey: "comment",
      header: "Comment",
      cell: ({ row }) => <span className="text-xs text-muted-foreground">{String(row.original.comment ?? "")}</span>,
    },
    {
      accessorKey: "is_approved",
      header: "Status",
      cell: ({ row }) => (
        <StatusBadge status={row.original.is_approved ? "approved" : "pending"} />
      ),
    },
    {
      id: "actions",
      header: "",
      cell: ({ row }) => (
        <div className="flex justify-end gap-1">
          <Button
            size="icon"
            variant="ghost"
            onClick={() => moderateMut.mutate({ id: String(row.original.id), is_approved: true })}
            aria-label="Approve review"
          >
            <Check className="h-4 w-4 text-success" />
          </Button>
          <Button
            size="icon"
            variant="ghost"
            onClick={() => moderateMut.mutate({ id: String(row.original.id), is_approved: false })}
            aria-label="Reject review"
          >
            <X className="h-4 w-4 text-destructive" />
          </Button>
        </div>
      ),
    },
  ];

  return (
    <TenantPermissionGate feature={["customers", "ecommerce_customers", "ecommerce_reviews"]} level="view">
      <div className="space-y-6">
        <PageHeader
          title="Customers & Reviews"
          description="Manage storefront shoppers, POS directory profiles, and customer review moderation."
          actions={
            steadfastFraudReady ? (
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  setFraudPhone("");
                  setFraudModalOpen(true);
                }}
                className="gap-1.5"
              >
                <ShieldCheck className="h-3.5 w-3.5 text-primary" /> SteadFast Fraud Check
              </Button>
            ) : null
          }
        />

        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant={tab === "storefront" ? "default" : "outline"}
            onClick={() => {
              setTab("storefront");
              pager.reset();
            }}
          >
            Storefront Customers
          </Button>
          <Button
            size="sm"
            variant={tab === "pos" ? "default" : "outline"}
            onClick={() => {
              setTab("pos");
              pager.reset();
            }}
          >
            POS Directory
          </Button>
          <Button
            size="sm"
            variant={tab === "reviews" ? "default" : "outline"}
            onClick={() => {
              setTab("reviews");
              pager.reset();
            }}
          >
            Reviews Moderation
          </Button>
        </div>

        <DataTable
          columns={tab === "reviews" ? reviewCols : customerCols}
          data={
            tab === "storefront"
              ? sfCustomers?.items ?? []
              : tab === "pos"
              ? posCustomers?.items ?? []
              : reviews?.items ?? []
          }
          loading={tab === "storefront" ? sfLoading : tab === "pos" ? posLoading : revLoading}
          fetching={tab === "storefront" ? sfFetching : tab === "pos" ? posFetching : revFetching}
          pagination={
            tab === "storefront"
              ? sfCustomers?.pagination
              : tab === "pos"
              ? posCustomers?.pagination
              : reviews?.pagination
          }
          onCursorChange={
            (tab === "storefront"
              ? sfCustomers?.pagination
              : tab === "pos"
              ? posCustomers?.pagination
              : reviews?.pagination)
              ? pager.onCursorChange
              : undefined
          }
          pageSize={pager.pageSize}
          onPageSizeChange={
            (tab === "storefront"
              ? sfCustomers?.pagination
              : tab === "pos"
              ? posCustomers?.pagination
              : reviews?.pagination)
              ? pager.onPageSizeChange
              : undefined
          }
          pageNumber={pager.pageNumber}
          searchValue={tab === "reviews" ? undefined : search}
          onSearchChange={
            tab === "reviews"
              ? undefined
              : (val) => {
                  setSearch(val);
                  pager.reset();
                }
          }
          searchPlaceholder="Search customers..."
          emptyTitle="No records found"
        />

        <SteadFastFraudCheckModal
          open={fraudModalOpen}
          initialPhone={fraudPhone}
          onClose={() => setFraudModalOpen(false)}
        />
      </div>
    </TenantPermissionGate>
  );
}
