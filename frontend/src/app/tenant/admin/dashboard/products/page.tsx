"use client";

import { useState } from "react";
import Link from "next/link";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { DataTableColumnDef as ColumnDef } from "@/components/dashboard/data-table";
import { toast } from "sonner";
import { Edit, Plus, Trash2 } from "lucide-react";
import { productsApi, type ProductRecord } from "@/lib/api/modules/products.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { useCursorPagination } from "@/lib/hooks/use-cursor-pagination";
import { PageHeader } from "@/components/dashboard/page-header";
import { DataTable } from "@/components/dashboard/data-table";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { ConfirmDialog } from "@/components/dashboard/confirm-dialog";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { formatMoney } from "@/lib/utils/format";
import { useDebouncedValue } from "@/lib/hooks/use-debounced-value";

export default function TenantProductsPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebouncedValue(search, 250);
  const pager = useCursorPagination(10);
  const [deleteTarget, setDeleteTarget] = useState<ProductRecord | null>(null);

  const { data, isLoading, isFetching } = useQuery({
    queryKey: queryKeys.inventory.products({
      search: debouncedSearch,
      cursor: pager.cursor,
      page_size: pager.pageSize,
    }),
    queryFn: () =>
      productsApi.list({
        search: debouncedSearch || undefined,
        cursor: pager.cursor,
        page_size: pager.pageSize,
      }),
    placeholderData: keepPreviousData,
  });

  const publishMut = useMutation({
    mutationFn: ({ id, is_published }: { id: string; is_published: boolean }) =>
      productsApi.update(id, { is_published }),
    onSuccess: () => {
      toast.success("Storefront visibility updated.");
      queryClient.invalidateQueries({ queryKey: ["inventory", "products"] });
    },
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => productsApi.delete(id),
    onSuccess: () => {
      toast.success("Product deleted.");
      setDeleteTarget(null);
      queryClient.invalidateQueries({ queryKey: ["inventory", "products"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not delete product."),
  });

  const columns: ColumnDef<ProductRecord>[] = [
    {
      accessorKey: "name",
      header: "Product",
      cell: ({ row }) => {
        const firstImg = row.original.images?.[0];
        const thumbUrl = typeof firstImg === "string" ? firstImg : firstImg?.url;
        return (
          <div className="flex items-center gap-3">
            {thumbUrl ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={thumbUrl}
                alt={row.original.name}
                className="h-10 w-10 shrink-0 rounded-lg border border-border object-cover bg-surface-subtle"
              />
            ) : (
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-border bg-surface-subtle text-[10px] font-mono text-muted-foreground">
                SKU
              </div>
            )}
            <div className="min-w-0">
              <Link
                href={`/dashboard/products/${row.original.id}`}
                className="font-semibold text-foreground hover:text-primary hover:underline"
              >
                {row.original.name}
              </Link>
              <p className="font-mono text-xs text-muted-foreground">
                SKU: {row.original.sku} {row.original.category_name ? `· ${row.original.category_name}` : ""}
              </p>
            </div>
          </div>
        );
      },
    },
    {
      accessorKey: "price",
      header: "Price",
      cell: ({ row }) => (
        <span className="font-mono font-medium">
          {formatMoney(row.original.price ?? row.original.selling_price ?? 0)}
        </span>
      ),
    },
    {
      accessorKey: "stock_quantity",
      header: "Alert / Stock",
      cell: ({ row }) => (
        <span className="font-mono text-xs text-muted-foreground">
          {row.original.stock_quantity !== undefined
            ? row.original.stock_quantity
            : row.original.min_qty_alert !== undefined
            ? `Alert ≤ ${row.original.min_qty_alert}`
            : "—"}
        </span>
      ),
    },
    {
      accessorKey: "is_published",
      header: "Storefront",
      cell: ({ row }) => (
        <Switch
          checked={row.original.is_published !== false}
          onCheckedChange={(checked) =>
            publishMut.mutate({ id: row.original.id, is_published: checked })
          }
          aria-label={`Publish ${row.original.name}`}
        />
      ),
    },
    {
      accessorKey: "is_active",
      header: "Status",
      cell: ({ row }) => (
        <StatusBadge status={row.original.is_active ? "active" : "inactive"} />
      ),
    },
    {
      id: "actions",
      header: "",
      cell: ({ row }) => (
        <div className="flex items-center justify-end gap-1">
          <Link href={`/dashboard/products/${row.original.id}`}>
            <Button size="icon" variant="ghost" aria-label="Edit product">
              <Edit className="h-4 w-4" />
            </Button>
          </Link>
          <Button
            size="icon"
            variant="ghost"
            onClick={() => setDeleteTarget(row.original)}
            aria-label="Delete product"
          >
            <Trash2 className="h-4 w-4 text-destructive" />
          </Button>
        </div>
      ),
    },
  ];

  return (
    <TenantPermissionGate feature="products" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Products"
          description="Manage your catalog SKUs, pricing, images, and online storefront publishing."
          actions={
            <Link href="/dashboard/products/new">
              <Button className="gap-1.5">
                <Plus className="h-4 w-4" /> Add Product
              </Button>
            </Link>
          }
        />

        <DataTable
          columns={columns}
          data={data?.items ?? []}
          loading={isLoading}
          fetching={isFetching}
          pagination={data?.pagination}
          onCursorChange={data?.pagination ? pager.onCursorChange : undefined}
          pageSize={pager.pageSize}
          onPageSizeChange={data?.pagination ? pager.onPageSizeChange : undefined}
          pageNumber={pager.pageNumber}
          searchValue={search}
          onSearchChange={(val) => {
            setSearch(val);
            pager.reset();
          }}
          searchPlaceholder="Search products by name, SKU, or barcode..."
          emptyTitle="No products in catalog yet"
        />

        <ConfirmDialog
          open={Boolean(deleteTarget)}
          onClose={() => setDeleteTarget(null)}
          title={`Delete ${deleteTarget?.name ?? "product"}?`}
          description="This removes the product from active inventory and storefront listings."
          confirmLabel="Delete Product"
          destructive
          loading={deleteMut.isPending}
          onConfirm={() => {
            if (deleteTarget) deleteMut.mutate(deleteTarget.id);
          }}
        />
      </div>
    </TenantPermissionGate>
  );
}
