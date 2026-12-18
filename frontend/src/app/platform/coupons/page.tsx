"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { DataTableColumnDef as ColumnDef } from "@/components/dashboard/data-table";
import { toast } from "sonner";
import { Plus, Trash2 } from "lucide-react";
import { platformApi, type PlatformCouponRecord } from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { DataTable } from "@/components/dashboard/data-table";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { PlatformPermissionGate } from "@/components/dashboard/permission-gate";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";

export default function PlatformCouponsPage() {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [code, setCode] = useState("");
  const [discountType, setDiscountType] = useState<"percentage" | "fixed">("percentage");
  const [discountValue, setDiscountValue] = useState("20");
  const [maxUses, setMaxUses] = useState("100");
  const [description, setDescription] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.platform.coupons,
    queryFn: () => platformApi.listCoupons(),
  });

  const createMut = useMutation({
    mutationFn: () =>
      platformApi.createCoupon({
        code: code.toUpperCase().trim(),
        discount_type: discountType,
        discount_value: Number(discountValue),
        max_uses: maxUses ? Number(maxUses) : null,
        description,
        is_active: true,
      }),
    onSuccess: () => {
      toast.success("Platform coupon created.");
      setOpen(false);
      setCode("");
      setDescription("");
      queryClient.invalidateQueries({ queryKey: queryKeys.platform.coupons });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not create coupon."),
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => platformApi.deleteCoupon(id),
    onSuccess: () => {
      toast.success("Coupon deleted.");
      queryClient.invalidateQueries({ queryKey: queryKeys.platform.coupons });
    },
  });

  const columns: ColumnDef<PlatformCouponRecord>[] = [
    {
      accessorKey: "code",
      header: "Code",
      cell: ({ row }) => <span className="font-mono font-semibold text-primary">{row.original.code}</span>,
    },
    {
      accessorKey: "discount_value",
      header: "Discount",
      cell: ({ row }) =>
        row.original.discount_type === "percentage"
          ? `${row.original.discount_value}%`
          : `$${row.original.discount_value}`,
    },
    {
      accessorKey: "used_count",
      header: "Redemptions",
      cell: ({ row }) => `${row.original.used_count} / ${row.original.max_uses ?? "∞"}`,
    },
    {
      accessorKey: "is_active",
      header: "Status",
      cell: ({ row }) => <StatusBadge status={row.original.is_active ? "active" : "inactive"} />,
    },
    {
      id: "actions",
      header: "",
      cell: ({ row }) => (
        <div className="flex justify-end">
          <Button
            size="icon"
            variant="ghost"
            onClick={() => deleteMut.mutate(row.original.id)}
            aria-label="Delete coupon"
          >
            <Trash2 className="h-4 w-4 text-danger" />
          </Button>
        </div>
      ),
    },
  ];

  return (
    <PlatformPermissionGate moduleKey="platform.billing" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Platform Coupons"
          description="Discount codes tenants can apply during subscription checkout and upgrades."
          actions={
            <Button onClick={() => setOpen(true)} className="gap-1.5">
              <Plus className="h-4 w-4" /> Create Coupon
            </Button>
          }
        />

        <DataTable
          columns={columns}
          data={data?.items ?? []}
          loading={isLoading}
          emptyTitle="No platform coupons created yet"
        />

        <Dialog open={open} onClose={() => setOpen(false)} title="Create Subscription Coupon">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createMut.mutate();
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <Label htmlFor="pc-code">Coupon Code</Label>
              <Input id="pc-code" required value={code} onChange={(e) => setCode(e.target.value)} placeholder="LAUNCH20" />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="pc-type">Type</Label>
                <Select
                  id="pc-type"
                  value={discountType}
                  onChange={(e) => setDiscountType(e.target.value as "percentage" | "fixed")}
                >
                  <option value="percentage">Percentage (%)</option>
                  <option value="fixed">Fixed Amount</option>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="pc-val">Value</Label>
                <Input id="pc-val" type="number" step="0.01" required value={discountValue} onChange={(e) => setDiscountValue(e.target.value)} />
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="pc-max">Max Redemptions</Label>
              <Input id="pc-max" type="number" value={maxUses} onChange={(e) => setMaxUses(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="pc-desc">Description</Label>
              <Input id="pc-desc" value={description} onChange={(e) => setDescription(e.target.value)} />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={createMut.isPending}>Create Coupon</Button>
            </div>
          </form>
        </Dialog>
      </div>
    </PlatformPermissionGate>
  );
}
