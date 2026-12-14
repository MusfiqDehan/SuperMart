"use client";

import { useState, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { CheckCircle2, Clock, Download, Search, Truck, XCircle } from "lucide-react";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import type {
  CourierShipmentRecord,
  ManualPaymentRecord,
} from "@/lib/api/modules/integrations.api";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { formatDateTime, formatMoney } from "@/lib/utils/format";

function OrderTrackingInner() {
  const searchParams = useSearchParams();
  const initialOrder = searchParams.get("order") || searchParams.get("order_number") || "";
  const paymentParam = searchParams.get("payment") || searchParams.get("status") || "";

  const [lookupInput, setLookupInput] = useState(initialOrder);
  const [activeOrderNumber, setActiveOrderNumber] = useState(initialOrder);

  const { data: order, isLoading, isError } = useQuery({
    queryKey: ["storefront", "track-order", activeOrderNumber],
    queryFn: () => storefrontApi.trackOrder(activeOrderNumber),
    enabled: Boolean(activeOrderNumber),
    retry: false,
  });

  const manualPayment = order?.manual_payment as ManualPaymentRecord | undefined;
  const shipments = Array.isArray(order?.courier_shipments)
    ? (order.courier_shipments as CourierShipmentRecord[])
    : [];

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-12 sm:px-6">
      {paymentParam === "pending_verification" ? (
        <div className="flex items-center gap-3 rounded-xl border border-warning/35 bg-warning/10 p-4 text-sm text-warning">
          <Clock className="h-5 w-5 shrink-0" />
          <p className="font-medium">
            Your order has been received and your bKash TrxID is awaiting store verification!
          </p>
        </div>
      ) : paymentParam === "success" || paymentParam === "confirmed" ? (
        <div className="flex items-center gap-3 rounded-xl border border-success/30 bg-success/10 p-4 text-sm text-success">
          <CheckCircle2 className="h-5 w-5 shrink-0" />
          <p className="font-medium">
            Your order has been received! Track live fulfillment status below.
          </p>
        </div>
      ) : paymentParam === "failed" || paymentParam === "cancelled" ? (
        <div className="flex items-center gap-3 rounded-xl border border-destructive/30 bg-destructive/10 p-4 text-sm text-destructive">
          <XCircle className="h-5 w-5 shrink-0" />
          <p className="font-medium">
            Payment was {paymentParam}. Your order has not been charged.
          </p>
        </div>
      ) : null}

      <div>
        <h1 className="font-heading text-3xl font-bold">Track Your Order</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Enter your order number to check live fulfillment, courier tracking, and payment status.
        </p>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          setActiveOrderNumber(lookupInput.trim());
        }}
        className="flex gap-2"
      >
        <Input
          value={lookupInput}
          onChange={(e) => setLookupInput(e.target.value)}
          placeholder="EC-..."
        />
        <Button type="submit" className="gap-1.5">
          <Search className="h-4 w-4" /> Lookup
        </Button>
      </form>

      {isLoading ? (
        <div className="h-48 animate-pulse rounded-xl border border-border bg-card" />
      ) : isError ? (
        <Card>
          <CardContent className="py-10 text-center text-sm text-muted-foreground">
            We could not find an order matching{" "}
            <span className="font-mono">{activeOrderNumber}</span>.
          </CardContent>
        </Card>
      ) : order ? (
        <div className="space-y-4">
          <Card>
            <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="font-mono">
                  {String(order.order_number ?? activeOrderNumber)}
                </CardTitle>
                <p className="text-xs text-muted-foreground">
                  Placed {formatDateTime(order.created_at as string | undefined)}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={String(order.status ?? "pending")} />
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    storefrontApi
                      .downloadCustomerOrderInvoice(
                        String(order.order_number ?? activeOrderNumber)
                      )
                      .catch(() => toast.error("Invoice download unavailable."))
                  }
                  className="gap-1"
                >
                  <Download className="h-3.5 w-3.5" /> Invoice
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              {manualPayment ? (
                <div className="rounded-lg border border-border bg-surface-subtle/50 p-3 text-xs space-y-1">
                  <p className="font-semibold text-foreground">bKash Personal Payment</p>
                  <p className="text-muted-foreground">
                    Sender: <span className="font-mono">{manualPayment.sender_number}</span> ·
                    TrxID: <span className="font-mono">{manualPayment.trx_id}</span>
                  </p>
                  <p className="text-muted-foreground">
                    Verification status:{" "}
                    <strong className="capitalize text-foreground">
                      {manualPayment.status.replace(/_/g, " ")}
                    </strong>
                  </p>
                </div>
              ) : null}

              <div className="flex justify-between border-t border-border pt-3 font-semibold">
                <span>Grand Total</span>
                <span className="font-mono">
                  {formatMoney(Number(order.grand_total ?? order.total ?? 0))}
                </span>
              </div>
            </CardContent>
          </Card>

          {shipments.length > 0 ? (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Truck className="h-4 w-4 text-primary" /> Courier Delivery Tracking
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {shipments.map((s, idx) => (
                  <div
                    key={s.consignment_id || idx}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-surface-subtle/40 p-3 text-xs"
                  >
                    <div>
                      <p className="font-semibold text-foreground">
                        {s.provider === "steadfast_courier"
                          ? "SteadFast Courier"
                          : "Pathao Courier"}
                      </p>
                      <p className="font-mono text-muted-foreground">
                        Tracking: {s.tracking_code || s.consignment_id}
                      </p>
                    </div>
                    <StatusBadge status={s.status} />
                  </div>
                ))}
              </CardContent>
            </Card>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

export default function StorefrontOrderTrackingPage() {
  return (
    <Suspense fallback={<div className="mx-auto max-w-3xl px-4 py-12" />}>
      <OrderTrackingInner />
    </Suspense>
  );
}
