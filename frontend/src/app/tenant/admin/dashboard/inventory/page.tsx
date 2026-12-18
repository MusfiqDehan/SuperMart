"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { DataTableColumnDef as ColumnDef } from "@/components/dashboard/data-table";
import { toast } from "sonner";
import { ArrowLeftRight, Plus } from "lucide-react";
import { inventoryApi } from "@/lib/api/modules/inventory.api";
import { productsApi } from "@/lib/api/modules/products.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { DataTable } from "@/components/dashboard/data-table";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { formatDateTime } from "@/lib/utils/format";

type InvTab = "levels" | "adjustments" | "transfers" | "movements" | "low_stock" | "expired";

export default function InventoryPage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<InvTab>("levels");
  const [adjOpen, setAdjOpen] = useState(false);
  const [productId, setProductId] = useState("");
  const [warehouseId, setWarehouseId] = useState("");
  const [quantity, setQuantity] = useState("10");
  const [adjType, setAdjType] = useState("addition");
  const [reason, setReason] = useState("Restock count");

  const { data: levels, isLoading: levelsLoading } = useQuery({
    queryKey: queryKeys.inventory.stockLevels(),
    queryFn: () => inventoryApi.listStockLevels(),
    enabled: tab === "levels",
  });
  const { data: adjustments, isLoading: adjLoading } = useQuery({
    queryKey: queryKeys.inventory.stockAdjustments(),
    queryFn: () => inventoryApi.listStockAdjustments(),
    enabled: tab === "adjustments",
  });
  const { data: transfers, isLoading: trLoading } = useQuery({
    queryKey: queryKeys.inventory.stockTransfers(),
    queryFn: () => inventoryApi.listStockTransfers(),
    enabled: tab === "transfers",
  });
  const { data: movements, isLoading: mvLoading } = useQuery({
    queryKey: queryKeys.inventory.stockMovements(),
    queryFn: () => inventoryApi.listStockMovements(),
    enabled: tab === "movements",
  });
  const { data: lowStock, isLoading: lsLoading } = useQuery({
    queryKey: queryKeys.inventory.lowStock,
    queryFn: () => inventoryApi.listLowStock(),
    enabled: tab === "low_stock",
  });
  const { data: expired, isLoading: expLoading } = useQuery({
    queryKey: queryKeys.inventory.expired,
    queryFn: () => inventoryApi.listExpired(),
    enabled: tab === "expired",
  });

  const { data: products } = useQuery({
    queryKey: queryKeys.inventory.products(),
    queryFn: () => productsApi.list({ page_size: 100 }),
    enabled: adjOpen,
  });
  const { data: warehouses } = useQuery({
    queryKey: queryKeys.inventory.warehouses,
    queryFn: () => inventoryApi.listWarehouses(),
    enabled: adjOpen,
  });

  const createAdjMut = useMutation({
    mutationFn: () =>
      inventoryApi.createStockAdjustment({
        product: productId,
        warehouse: warehouseId || undefined,
        adjustment_type: adjType,
        quantity: Number(quantity),
        reason,
      }),
    onSuccess: () => {
      toast.success("Stock adjustment recorded.");
      setAdjOpen(false);
      queryClient.invalidateQueries({ queryKey: ["inventory", "stock-levels"] });
      queryClient.invalidateQueries({ queryKey: ["inventory", "stock-adjustments"] });
      queryClient.invalidateQueries({ queryKey: ["inventory", "stock-movements"] });
      queryClient.invalidateQueries({ queryKey: queryKeys.inventory.lowStock });
      queryClient.invalidateQueries({ queryKey: ["inventory", "dashboard"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Adjustment failed."),
  });

  const transferActionMut = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "dispatch" | "receive" }) =>
      action === "dispatch"
        ? inventoryApi.dispatchStockTransfer(id)
        : inventoryApi.receiveStockTransfer(id),
    onSuccess: () => {
      toast.success("Stock transfer updated.");
      queryClient.invalidateQueries({ queryKey: ["inventory", "stock-transfers"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Transfer action failed."),
  });

  const levelCols: ColumnDef<Record<string, unknown>>[] = [
    {
      accessorKey: "product_name",
      header: "Product",
      cell: ({ row }) => (
        <span className="font-medium text-foreground">
          {String(row.original.product_name ?? row.original.name ?? "—")}
        </span>
      ),
    },
    {
      accessorKey: "warehouse_name",
      header: "Warehouse",
      cell: ({ row }) => String(row.original.warehouse_name ?? "Default"),
    },
    {
      accessorKey: "quantity",
      header: "Available Qty",
      cell: ({ row }) => (
        <span className="font-mono font-semibold">
          {String(row.original.quantity ?? row.original.stock_quantity ?? 0)}
        </span>
      ),
    },
    {
      accessorKey: "updated_at",
      header: "Updated",
      cell: ({ row }) => (
        <span className="text-xs text-muted-foreground">
          {formatDateTime(row.original.updated_at as string | undefined)}
        </span>
      ),
    },
  ];

  const transferCols: ColumnDef<Record<string, unknown>>[] = [
    {
      accessorKey: "reference_number",
      header: "Reference",
      cell: ({ row }) => (
        <span className="font-mono font-semibold">
          {String(row.original.reference_number ?? row.original.id)}
        </span>
      ),
    },
    {
      accessorKey: "status",
      header: "Status",
      cell: ({ row }) => <StatusBadge status={String(row.original.status ?? "pending")} />,
    },
    {
      id: "actions",
      header: "",
      cell: ({ row }) => {
        const st = String(row.original.status ?? "");
        return (
          <div className="flex justify-end gap-1.5">
            {st === "pending" || st === "draft" ? (
              <Button
                size="sm"
                variant="outline"
                onClick={() => transferActionMut.mutate({ id: String(row.original.id), action: "dispatch" })}
              >
                Dispatch
              </Button>
            ) : null}
            {st === "in_transit" || st === "dispatched" ? (
              <Button
                size="sm"
                onClick={() => transferActionMut.mutate({ id: String(row.original.id), action: "receive" })}
              >
                Receive
              </Button>
            ) : null}
          </div>
        );
      },
    },
  ];

  const activeRows =
    tab === "levels"
      ? levels?.items ?? []
      : tab === "adjustments"
      ? adjustments?.items ?? []
      : tab === "transfers"
      ? transfers?.items ?? []
      : tab === "movements"
      ? movements?.items ?? []
      : tab === "low_stock"
      ? lowStock?.items ?? []
      : expired?.items ?? [];

  const activeLoading =
    tab === "levels"
      ? levelsLoading
      : tab === "adjustments"
      ? adjLoading
      : tab === "transfers"
      ? trLoading
      : tab === "movements"
      ? mvLoading
      : tab === "low_stock"
      ? lsLoading
      : expLoading;

  return (
    <TenantPermissionGate feature="inventory" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Inventory Control"
          description="Live warehouse stock levels, adjustments, inter-branch transfers, movements, and expiry alerts."
          actions={
            <Button onClick={() => setAdjOpen(true)} className="gap-1.5">
              <Plus className="h-4 w-4" /> Stock Adjustment
            </Button>
          }
        />

        <div className="flex flex-wrap gap-2">
          {(
            [
              ["levels", "Stock Levels"],
              ["adjustments", "Adjustments"],
              ["transfers", "Transfers"],
              ["movements", "Stock History"],
              ["low_stock", "Low Stock"],
              ["expired", "Expired"],
            ] as const
          ).map(([id, label]) => (
            <Button
              key={id}
              size="sm"
              variant={tab === id ? "default" : "outline"}
              onClick={() => setTab(id)}
              className="gap-1.5"
            >
              {id === "transfers" ? <ArrowLeftRight className="h-3.5 w-3.5" /> : null}
              {label}
            </Button>
          ))}
        </div>

        <DataTable
          columns={tab === "transfers" ? transferCols : levelCols}
          data={activeRows}
          loading={activeLoading}
          emptyTitle="No inventory records in this view"
        />

        <Dialog open={adjOpen} onClose={() => setAdjOpen(false)} title="Record Stock Adjustment">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createAdjMut.mutate();
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <Label htmlFor="adj-prod">Product</Label>
              <Select id="adj-prod" required value={productId} onChange={(e) => setProductId(e.target.value)}>
                <option value="">Select product...</option>
                {(products?.items ?? []).map((p) => (
                  <option key={p.id} value={p.id}>{p.name} ({p.sku})</option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="adj-wh">Warehouse</Label>
              <Select id="adj-wh" value={warehouseId} onChange={(e) => setWarehouseId(e.target.value)}>
                <option value="">Default warehouse</option>
                {(warehouses?.items ?? []).map((w) => (
                  <option key={String(w.id)} value={String(w.id)}>{String(w.name)}</option>
                ))}
              </Select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="adj-type">Type</Label>
                <Select id="adj-type" value={adjType} onChange={(e) => setAdjType(e.target.value)}>
                  <option value="addition">Addition (+)</option>
                  <option value="subtraction">Subtraction (-)</option>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="adj-qty">Quantity</Label>
                <Input id="adj-qty" type="number" min="1" required value={quantity} onChange={(e) => setQuantity(e.target.value)} />
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="adj-reason">Reason</Label>
              <Input id="adj-reason" value={reason} onChange={(e) => setReason(e.target.value)} />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setAdjOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={createAdjMut.isPending}>Save Adjustment</Button>
            </div>
          </form>
        </Dialog>
      </div>
    </TenantPermissionGate>
  );
}
