"use client";

import { use, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  ArrowLeft,
  CheckCircle2,
  Copy,
  Download,
  Printer,
  RefreshCw,
  ShieldCheck,
  Truck,
  XCircle,
} from "lucide-react";
import { ordersApi } from "@/lib/api/modules/orders.api";
import {
  integrationsApi,
  type CourierShipmentRecord,
  type ManualPaymentRecord,
} from "@/lib/api/modules/integrations.api";
import { queryKeys } from "@/lib/api/query-keys";
import { useTenantAccess } from "@/lib/auth/use-tenant-access";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { PluginBrandIcon } from "@/components/integrations/plugin-brand-icon";
import { CourierDispatchDialog } from "@/components/integrations/courier-dispatch-dialog";
import { SteadFastFraudCheckCard } from "@/components/integrations/steadfast-fraud-check";
import { formatDateTime, formatMoney } from "@/lib/utils/format";

export default function TenantOrderDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const queryClient = useQueryClient();
  const { hasFeature, can, access } = useTenantAccess();
  const [nextStatus, setNextStatus] = useState("");
  const [verifyNote, setVerifyNote] = useState("");
  const [dispatchOpen, setDispatchOpen] = useState(false);

  const canViewIntegrations =
    hasFeature("integrations") && can("integrations", "view");
  const isReadOnly = Boolean(access?.is_read_only);

  const { data: order, isLoading } = useQuery({
    queryKey: queryKeys.ecommerce.adminOrder(id),
    queryFn: () => ordersApi.getOnlineOrder(id),
  });

  const { data: integrationsData } = useQuery({
    queryKey: queryKeys.integrations.tenantList,
    queryFn: () => integrationsApi.listTenant(),
    enabled: canViewIntegrations,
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

  const verifyPaymentMut = useMutation({
    mutationFn: (action: "approve" | "reject") =>
      ordersApi.verifyManualPayment(id, { action, note: verifyNote }),
    onSuccess: (_, action) => {
      toast.success(
        action === "approve"
          ? "bKash payment approved and order confirmed!"
          : "bKash payment rejected and stock released."
      );
      setVerifyNote("");
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminOrder(id) });
      queryClient.invalidateQueries({ queryKey: ["ecommerce", "admin", "orders"] });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Verification action failed."),
  });

  const syncShipmentMut = useMutation({
    mutationFn: (shipmentId: string) => integrationsApi.syncShipment(shipmentId),
    onSuccess: () => {
      toast.success("Courier status refreshed.");
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminOrder(id) });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not sync shipment status."),
  });

  if (isLoading) return <Skeleton className="h-96 w-full" />;
  if (!order) return <p className="text-sm text-muted-foreground">Order not found.</p>;

  const items = Array.isArray(order.lines)
    ? (order.lines as Array<Record<string, unknown>>)
    : Array.isArray(order.items)
      ? (order.items as Array<Record<string, unknown>>)
      : [];
  const currentStatus = nextStatus || String(order.status ?? "pending_payment");
  const manualPayment = order.manual_payment as ManualPaymentRecord | null | undefined;
  const shipments = Array.isArray(order.courier_shipments)
    ? (order.courier_shipments as CourierShipmentRecord[])
    : [];

  const activeCouriers = (integrationsData?.items ?? []).filter(
    (p) =>
      p.category === "courier" &&
      p.config.is_enabled &&
      p.config.is_configured
  );

  const shippingSnap = (order.shipping_snapshot as Record<string, unknown> | undefined) ?? {};
  const formattedAddress =
    typeof order.shipping_address === "string" && order.shipping_address
      ? order.shipping_address
      : [shippingSnap.line1, shippingSnap.line2, shippingSnap.city, shippingSnap.region]
          .filter(Boolean)
          .join(", ") || "Pickup / Not specified";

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
              {activeCouriers.length > 0 &&
              !isReadOnly &&
              can("ecommerce_orders", "edit") &&
              shipments.length === 0 &&
              currentStatus !== "cancelled" &&
              currentStatus !== "expired" ? (
                <Button
                  size="sm"
                  onClick={() => setDispatchOpen(true)}
                  className="gap-1.5"
                >
                  <Truck className="h-3.5 w-3.5" /> Dispatch via Courier
                </Button>
              ) : null}
              <Select
                value={currentStatus}
                disabled={isReadOnly || !can("ecommerce_orders", "edit")}
                onChange={(e) => {
                  setNextStatus(e.target.value);
                  statusMut.mutate(e.target.value);
                }}
                className="w-44"
              >
                <option value="pending_payment">Pending Payment</option>
                <option value="pending_verification">Pending Verification</option>
                <option value="confirmed">Confirmed</option>
                <option value="fulfilling">Fulfilling</option>
                <option value="fulfilled">Fulfilled</option>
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

        {/* bKash Personal Manual Payment Verification Banner */}
        {manualPayment ? (
          <Card
            className={
              manualPayment.status === "pending_verification"
                ? "border-warning/40 bg-warning/5"
                : manualPayment.status === "approved"
                  ? "border-success/35 bg-success/5"
                  : "border-destructive/35 bg-destructive/5"
            }
          >
            <CardHeader className="pb-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="flex items-center gap-2 text-sm">
                  <PluginBrandIcon slug="bkash_personal" size="sm" />
                  bKash Personal Payment Proof
                </CardTitle>
                <StatusBadge status={manualPayment.status} />
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-3 text-xs sm:grid-cols-4">
                <div>
                  <p className="text-muted-foreground">Sender bKash Number</p>
                  <p className="mt-0.5 font-mono font-semibold text-foreground">
                    {manualPayment.sender_number}
                  </p>
                </div>
                <div>
                  <p className="text-muted-foreground">Transaction ID (TrxID)</p>
                  <div className="mt-0.5 flex items-center gap-1.5">
                    <span className="font-mono font-semibold text-foreground">
                      {manualPayment.trx_id}
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        navigator.clipboard?.writeText(manualPayment.trx_id);
                        toast.success("TrxID copied.");
                      }}
                      className="text-muted-foreground hover:text-foreground"
                      aria-label="Copy TrxID"
                    >
                      <Copy className="h-3 w-3" />
                    </button>
                  </div>
                </div>
                <div>
                  <p className="text-muted-foreground">Receiver Number</p>
                  <p className="mt-0.5 font-mono font-medium text-foreground">
                    {manualPayment.receiver_number ?? "—"}
                  </p>
                </div>
                <div>
                  <p className="text-muted-foreground">Payable Amount</p>
                  <p className="mt-0.5 font-mono font-semibold text-foreground">
                    {formatMoney(Number(manualPayment.amount ?? order.grand_total ?? 0))}
                    {Number(manualPayment.extra_charge_amount ?? 0) > 0
                      ? ` (incl. ${formatMoney(Number(manualPayment.extra_charge_amount))} fee)`
                      : ""}
                  </p>
                </div>
              </div>

              {manualPayment.status === "pending_verification" &&
              !isReadOnly &&
              can("ecommerce_orders", "edit") ? (
                <div className="flex flex-wrap items-center gap-2 border-t border-border pt-3">
                  <Input
                    value={verifyNote}
                    onChange={(e) => setVerifyNote(e.target.value)}
                    placeholder="Optional verification note (e.g. Verified in bKash SMS)..."
                    className="h-8 flex-1 min-w-48 text-xs"
                  />
                  <Button
                    size="sm"
                    disabled={verifyPaymentMut.isPending}
                    onClick={() => verifyPaymentMut.mutate("approve")}
                    className="gap-1.5 bg-success text-white hover:bg-success/90"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Approve & Confirm
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={verifyPaymentMut.isPending}
                    onClick={() => verifyPaymentMut.mutate("reject")}
                    className="gap-1.5 border-destructive/40 text-destructive hover:bg-destructive/10"
                  >
                    <XCircle className="h-3.5 w-3.5" /> Reject Payment
                  </Button>
                </div>
              ) : manualPayment.note ? (
                <p className="border-t border-border pt-2 text-xs text-muted-foreground">
                  <ShieldCheck className="mr-1 inline h-3.5 w-3.5" />
                  Verification note: {manualPayment.note}
                </p>
              ) : null}
            </CardContent>
          </Card>
        ) : null}

        <div className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-8">
            <Card>
              <CardHeader>
                <CardTitle>Order Items ({items.length})</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="divide-y divide-border">
                  {items.map((item, idx) => (
                    <div
                      key={String(item.id ?? idx)}
                      className="flex items-center justify-between py-3 text-sm"
                    >
                      <div>
                        <p className="font-medium text-foreground">
                          {String(item.product_name ?? item.name ?? "Product")}
                        </p>
                        <p className="text-xs text-muted-foreground">
                          Qty {String(item.quantity ?? 1)} ×{" "}
                          {formatMoney(Number(item.unit_price ?? item.price ?? 0))}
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
                      <span>
                        Discount {order.coupon_code ? `(${String(order.coupon_code)})` : ""}
                      </span>
                      <span>-{formatMoney(Number(order.discount_total))}</span>
                    </div>
                  ) : null}
                  <div className="flex justify-between text-muted-foreground">
                    <span>Shipping ({String(order.shipping_method_name ?? "Standard")})</span>
                    <span>{formatMoney(Number(order.shipping_fee ?? order.delivery_fee ?? 0))}</span>
                  </div>
                  {Number(order.extra_fee_total ?? 0) > 0 ? (
                    <div className="flex justify-between text-muted-foreground">
                      <span>Payment Processing / Cash-out Fee</span>
                      <span>{formatMoney(Number(order.extra_fee_total))}</span>
                    </div>
                  ) : null}
                  <div className="flex justify-between border-t border-border pt-2 font-semibold text-foreground">
                    <span>Grand Total</span>
                    <span className="font-mono">
                      {formatMoney(Number(order.grand_total ?? order.total ?? 0))}
                    </span>
                  </div>
                </div>
              </CardContent>
            </Card>

            {/* Courier Shipments & Tracking Timeline */}
            {shipments.length > 0 || activeCouriers.length > 0 ? (
              <Card>
                <CardHeader className="flex flex-row items-center justify-between gap-2 space-y-0">
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Truck className="h-4 w-4 text-primary" /> Courier Fulfillment & Tracking
                  </CardTitle>
                  {activeCouriers.length > 0 && !isReadOnly && can("ecommerce_orders", "edit") ? (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => setDispatchOpen(true)}
                      className="h-7 gap-1 text-xs"
                    >
                      <Truck className="h-3 w-3" /> Book Consignment
                    </Button>
                  ) : null}
                </CardHeader>
                <CardContent className="space-y-4">
                  {shipments.length === 0 ? (
                    <p className="text-xs text-muted-foreground">
                      No courier parcel has been booked yet. Click &ldquo;Book Consignment&rdquo; to
                      dispatch this order via{" "}
                      {activeCouriers.map((c) => c.name).join(" or ")}.
                    </p>
                  ) : (
                    shipments.map((s) => (
                      <div
                        key={s.id}
                        className="rounded-xl border border-border bg-surface-subtle/35 p-4 space-y-3"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2.5">
                            <PluginBrandIcon slug={s.provider} size="sm" />
                            <div>
                              <p className="text-xs font-semibold text-foreground">
                                {s.provider === "steadfast_courier"
                                  ? "SteadFast Courier"
                                  : "Pathao Courier"}
                              </p>
                              <p className="font-mono text-[11px] text-muted-foreground">
                                CID: {s.consignment_id}
                                {s.tracking_code && s.tracking_code !== s.consignment_id
                                  ? ` · Tracking: ${s.tracking_code}`
                                  : ""}
                              </p>
                            </div>
                          </div>
                          <div className="flex items-center gap-2">
                            <StatusBadge status={s.status} />
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={syncShipmentMut.isPending}
                              onClick={() => syncShipmentMut.mutate(s.id)}
                              className="h-7 gap-1 text-xs"
                            >
                              <RefreshCw className="h-3 w-3" /> Sync
                            </Button>
                          </div>
                        </div>

                        {Array.isArray(s.events) && s.events.length > 0 ? (
                          <div className="space-y-1.5 border-t border-border pt-2.5 text-xs">
                            {s.events.map((ev, i) => (
                              <div key={i} className="flex items-center justify-between gap-2">
                                <span className="text-foreground">
                                  <strong className="capitalize">{ev.status}</strong>
                                  {ev.note ? ` — ${ev.note}` : ""}
                                </span>
                                <span className="font-mono text-[11px] text-muted-foreground">
                                  {formatDateTime(ev.at)}
                                </span>
                              </div>
                            ))}
                          </div>
                        ) : null}
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>
            ) : null}
          </div>

          <div className="space-y-6 lg:col-span-4">
            <Card>
              <CardHeader>
                <CardTitle>Customer & Delivery</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                <p className="font-semibold text-foreground">
                  {String(shippingSnap.full_name ?? order.customer_name ?? "Guest")}
                </p>
                <p className="text-xs text-muted-foreground">
                  {String(order.email ?? order.customer_email ?? "")}
                </p>
                <p className="text-xs text-muted-foreground">
                  {String(order.phone ?? order.customer_phone ?? "")}
                </p>
                <div className="border-t border-border pt-3 text-xs text-muted-foreground">
                  <p className="font-medium text-foreground">Shipping Address</p>
                  <p className="mt-1">{formattedAddress}</p>
                </div>
              </CardContent>
            </Card>

            <SteadFastFraudCheckCard
              phone={String(
                order.phone ?? order.customer_phone ?? shippingSnap.phone ?? ""
              )}
            />

            <Card>
              <CardHeader>
                <CardTitle>Payment Summary</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">Method</span>
                  <span className="uppercase font-medium">
                    {String(order.payment_method ?? "cod").replace(/_/g, " ")}
                  </span>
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

        <CourierDispatchDialog
          open={dispatchOpen}
          onClose={() => setDispatchOpen(false)}
          order={order}
          availableCouriers={activeCouriers}
        />
      </div>
    </TenantPermissionGate>
  );
}
