"use client";

import { use, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, Download, Printer } from "lucide-react";
import { ordersApi } from "@/lib/api/modules/orders.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDateTime, formatMoney } from "@/lib/utils/format";

export default function TenantOrderDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const queryClient = useQueryClient();
  const [nextStatus, setNextStatus] = useState("");

  const { data: order, isLoading } = useQuery({
    queryKey: queryKeys.ecommerce.adminOrder(id),
    queryFn: () => ordersApi.getOnlineOrder(id),
  });

  const statusMut = useMutation({
    mutationFn: (status: string) => ordersApi.updateOnlineOrderStatus(id, { status }),
    onSuccess: () => {
      toast.success("Order status updated.");
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminOrder(id) });
      queryClient.invalidateQueries({ queryKey: ["ecommerce", "admin", "orders"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Status update failed."),
  });

  if (isLoading) return <Skeleton className="h-96 w-full" />;
  if (!order) return <p className="text-sm text-muted-foreground">Order not found.</p>;

  const items = Array.isArray(order.items) ? (order.items as Array<Record<string, unknown>>) : [];
  const currentStatus = nextStatus || String(order.status ?? "pending");

  return (
    <TenantPermissionGate feature="ecommerce_orders" level="view">
    <div className="space-y-6">
      <Link
        href="/dashboard/orders"
        className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="h-3.5 w-3.5" /> Back to Orders
      </Link>

      <PageHeader
        title={`Order ${String(order.order_number ?? id)}`}
        description={`Placed ${formatDateTime(order.created_at as string | undefined)}`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Select
              value={currentStatus}
              onChange={(e) => {
                setNextStatus(e.target.value);
                statusMut.mutate(e.target.value);
              }}
              className="w-40"
            >
              <option value="pending">Pending</option>
              <option value="confirmed">Confirmed</option>
              <option value="processing">Processing</option>
              <option value="shipped">Shipped</option>
              <option value="delivered">Delivered</option>
              <option value="cancelled">Cancelled</option>
            </Select>
            <Button
              size="sm"
              variant="outline"
              onClick={() =>
                ordersApi.downloadOnlineInvoice(id, String(order.order_number ?? ""))
              }
              className="gap-1.5"
            >
              <Download className="h-3.5 w-3.5" /> PDF Invoice
            </Button>
            <Button size="sm" variant="ghost" onClick={() => window.print()} className="gap-1.5">
              <Printer className="h-3.5 w-3.5" /> Print
            </Button>
          </div>
        }
      />

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-8">
          <CardHeader>
            <CardTitle>Order Items ({items.length})</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="divide-y divide-border">
              {items.map((item, idx) => (
                <div key={String(item.id ?? idx)} className="flex items-center justify-between py-3 text-sm">
                  <div>
                    <p className="font-medium text-foreground">
                      {String(item.product_name ?? item.name ?? "Product")}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      Qty {String(item.quantity ?? 1)} × {formatMoney(Number(item.unit_price ?? item.price ?? 0))}
                    </p>
                  </div>
                  <span className="font-mono font-semibold">
                    {formatMoney(Number(item.line_total ?? item.subtotal ?? 0))}
                  </span>
                </div>
              ))}
            </div>
            <div className="mt-4 space-y-1.5 border-t border-border pt-4 text-sm">
              <div className="flex justify-between text-muted-foreground">
                <span>Subtotal</span>
                <span>{formatMoney(Number(order.subtotal ?? 0))}</span>
              </div>
              {Number(order.discount_total ?? 0) > 0 ? (
                <div className="flex justify-between text-success">
                  <span>Discount {order.coupon_code ? `(${String(order.coupon_code)})` : ""}</span>
                  <span>-{formatMoney(Number(order.discount_total))}</span>
                </div>
              ) : null}
              <div className="flex justify-between text-muted-foreground">
                <span>Shipping ({String(order.shipping_method_name ?? "Standard")})</span>
                <span>{formatMoney(Number(order.shipping_fee ?? order.delivery_fee ?? 0))}</span>
              </div>
              <div className="flex justify-between border-t border-border pt-2 font-semibold text-foreground">
                <span>Grand Total</span>
                <span className="font-mono">{formatMoney(Number(order.grand_total ?? order.total ?? 0))}</span>
              </div>
            </div>
          </CardContent>
        </Card>

        <div className="space-y-6 lg:col-span-4">
          <Card>
            <CardHeader>
              <CardTitle>Customer & Delivery</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <p className="font-semibold text-foreground">{String(order.customer_name ?? "Guest")}</p>
              <p className="text-xs text-muted-foreground">{String(order.customer_email ?? "")}</p>
              <p className="text-xs text-muted-foreground">{String(order.customer_phone ?? "")}</p>
              <div className="border-t border-border pt-3 text-xs text-muted-foreground">
                <p className="font-medium text-foreground">Shipping Address</p>
                <p className="mt-1">{String(order.shipping_address ?? "Pickup / Not specified")}</p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Payment Summary</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <div className="flex items-center justify-between">
                <span className="text-muted-foreground">Method</span>
                <span className="uppercase font-medium">{String(order.payment_method ?? "cod")}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-muted-foreground">Payment Status</span>
                <StatusBadge status={String(order.payment_status ?? "pending")} />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-muted-foreground">Order Status</span>
                <StatusBadge status={String(order.status ?? "pending")} />
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
    </TenantPermissionGate>
  );
}
