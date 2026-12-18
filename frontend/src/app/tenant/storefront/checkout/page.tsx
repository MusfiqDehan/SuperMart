"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Copy, Lock, Truck, WifiOff } from "lucide-react";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { sanitizeExternalUrl } from "@/lib/security/sanitize-url";
import { useStorefrontContext } from "@/components/storefront/storefront-shell";
import { useStorefrontCartStore } from "@/stores/storefront-cart.store";
import { CheckoutSummary } from "@/themes/shared/commerce-primitives";
import { PluginBrandIcon } from "@/components/integrations/plugin-brand-icon";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { formatMoney } from "@/lib/utils/format";

interface PaymentMethodOption {
  id: "cod" | "sslcommerz" | "stripe" | "bkash_merchant" | "bkash_personal";
  label: string;
  description: string;
  meta?: {
    phone_number?: string;
    account_type?: string;
    extra_charge_percent?: string;
    instructions?: string;
    qr_image_url?: string | null;
  };
}

export default function StorefrontCheckoutPage() {
  const router = useRouter();
  const { config } = useStorefrontContext();
  const { items, couponCode, clear } = useStorefrontCartStore();

  const [customerName, setCustomerName] = useState("");
  const [customerEmail, setCustomerEmail] = useState("");
  const [customerPhone, setCustomerPhone] = useState("");
  const [shippingAddress, setShippingAddress] = useState("");
  const [city, setCity] = useState("");
  const [notes, setNotes] = useState("");
  const [shippingMethodId, setShippingMethodId] = useState("");
  const [paymentMethod, setPaymentMethod] = useState<PaymentMethodOption["id"]>("cod");
  const [bkashSenderNumber, setBkashSenderNumber] = useState("");
  const [bkashTrxId, setBkashTrxId] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const { data: liveConfig } = useQuery({
    queryKey: queryKeys.ecommerce.config,
    queryFn: () => storefrontApi.getConfig(),
  });

  const { data: shippingData } = useQuery({
    queryKey: queryKeys.ecommerce.shippingMethods,
    queryFn: () => storefrontApi.listShippingMethods(),
  });

  const { data: addressesData } = useQuery({
    queryKey: queryKeys.ecommerce.addresses,
    queryFn: () => storefrontApi.listAddresses(),
    retry: false,
  });

  const paymentMethods = useMemo<PaymentMethodOption[]>(
    () =>
      Array.isArray(liveConfig?.enabled_payment_methods)
        ? (liveConfig.enabled_payment_methods as PaymentMethodOption[])
        : [
            {
              id: "cod",
              label: "Cash on Delivery",
              description: "Pay when your order arrives",
            },
          ],
    [liveConfig]
  );

  useEffect(() => {
    const first = paymentMethods[0];
    if (first && !paymentMethods.some((m) => m.id === paymentMethod)) {
      setPaymentMethod(first.id);
    }
  }, [paymentMethods, paymentMethod]);

  const selectedPayment = paymentMethods.find((m) => m.id === paymentMethod);
  const shippingMethods = shippingData?.items ?? [];
  const selectedMethod =
    shippingMethods.find((m) => String(m.id) === shippingMethodId) ?? shippingMethods[0];
  const subtotal = items.reduce((s, i) => s + i.unitPrice * i.quantity, 0);
  const rawFee = Number(selectedMethod?.price ?? selectedMethod?.flat_fee ?? 0);
  const freeAbove =
    selectedMethod?.free_above !== null && selectedMethod?.free_above !== undefined
      ? Number(selectedMethod.free_above)
      : null;
  const shippingFee = freeAbove !== null && subtotal >= freeAbove ? 0 : rawFee;

  const bkashFeePct =
    paymentMethod === "bkash_personal"
      ? Number(selectedPayment?.meta?.extra_charge_percent ?? 0)
      : 0;
  const bkashExtraFee =
    bkashFeePct > 0
      ? Math.round(((subtotal + shippingFee) * bkashFeePct) / 100 * 100) / 100
      : 0;
  const payableTotal = subtotal + shippingFee + bkashExtraFee;

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (typeof navigator !== "undefined" && !navigator.onLine) {
      toast.error("You are offline. Reconnect to the internet before confirming your order.");
      return;
    }
    if (items.length === 0) {
      toast.error("Your cart is empty.");
      return;
    }
    if (paymentMethod === "bkash_personal") {
      if (!bkashSenderNumber.trim() || !bkashTrxId.trim()) {
        toast.error("Please enter your bKash Sender Number and Transaction ID (TrxID).");
        return;
      }
    }

    setSubmitting(true);
    try {
      await storefrontApi.syncOfflineCart(
        items.map((i) => ({
          product_id: i.productId,
          variant_id: i.variantId ?? null,
          quantity: i.quantity,
        }))
      );

      const idempotencyKey =
        typeof crypto !== "undefined" && crypto.randomUUID
          ? crypto.randomUUID()
          : `${Date.now()}-${Math.random().toString(36).slice(2)}`;

      const res = await storefrontApi.checkout({
        email: customerEmail,
        phone: customerPhone,
        shipping: {
          full_name: customerName,
          phone: customerPhone,
          line1: shippingAddress,
          city,
          notes,
        },
        shipping_method_id: selectedMethod ? String(selectedMethod.id) : undefined,
        payment_method: paymentMethod,
        coupon_code: couponCode || undefined,
        idempotency_key: idempotencyKey,
        bkash_sender_number:
          paymentMethod === "bkash_personal" ? bkashSenderNumber.trim() : undefined,
        bkash_trx_id:
          paymentMethod === "bkash_personal" ? bkashTrxId.trim() : undefined,
      });

      const gatewayUrl = sanitizeExternalUrl(
        res.gateway_url ?? res.payment_url ?? res.redirect_url
      );
      if (gatewayUrl) {
        clear();
        window.location.href = gatewayUrl;
        return;
      }

      const orderNumber = String(
        res.order_number ??
          (res.order as Record<string, unknown> | undefined)?.order_number ??
          ""
      );
      const orderStatus = String(res.status ?? "confirmed");
      clear();
      toast.success(
        orderStatus === "pending_verification"
          ? "Order placed! Awaiting bKash TrxID verification."
          : "Order confirmed!"
      );
      router.push(
        `/store/order?order=${encodeURIComponent(orderNumber)}&status=${encodeURIComponent(orderStatus)}`
      );
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Checkout could not be completed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <h1 className="font-heading text-3xl font-bold">Checkout</h1>

      <form onSubmit={onSubmit} className="mt-8 grid gap-8 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-8">
          <Card>
            <CardHeader>
              <CardTitle>1. Customer Information</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="co-name">Full Name</Label>
                <Input id="co-name" required value={customerName} onChange={(e) => setCustomerName(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="co-email">Email</Label>
                <Input id="co-email" type="email" required value={customerEmail} onChange={(e) => setCustomerEmail(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="co-phone">Phone Number</Label>
                <Input id="co-phone" required value={customerPhone} onChange={(e) => setCustomerPhone(e.target.value)} />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>2. Shipping Address</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {(addressesData?.items ?? []).length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {(addressesData?.items ?? []).map((addr) => (
                    <button
                      key={String(addr.id)}
                      type="button"
                      onClick={() => {
                        setShippingAddress(String(addr.line1 ?? addr.address_line1 ?? addr.street ?? ""));
                        setCity(String(addr.city ?? ""));
                      }}
                      className="rounded-lg border border-border bg-surface-subtle px-3 py-1.5 text-xs hover:border-primary"
                    >
                      Use saved: {String(addr.label ?? addr.city ?? "Address")}
                    </button>
                  ))}
                </div>
              ) : null}
              <div className="space-y-1.5">
                <Label htmlFor="co-addr">Street Address</Label>
                <Input id="co-addr" required value={shippingAddress} onChange={(e) => setShippingAddress(e.target.value)} />
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="co-city">City / Area</Label>
                  <Input id="co-city" required value={city} onChange={(e) => setCity(e.target.value)} />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="co-notes">Delivery Notes (optional)</Label>
                  <Textarea id="co-notes" rows={1} value={notes} onChange={(e) => setNotes(e.target.value)} />
                </div>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Truck className="h-4 w-4 text-primary" /> 3. Delivery Method
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {shippingMethods.length === 0 ? (
                <p className="text-xs text-muted-foreground">Standard Store Delivery (Free)</p>
              ) : (
                shippingMethods.map((m) => {
                  const id = String(m.id);
                  const active = (shippingMethodId || String(shippingMethods[0]?.id)) === id;
                  return (
                    <label
                      key={id}
                      className={`flex cursor-pointer items-center justify-between rounded-xl border p-3.5 text-sm ${
                        active ? "border-primary bg-primary-soft/30" : "border-border"
                      }`}
                    >
                      <div className="flex items-center gap-3">
                        <input
                          type="radio"
                          name="shipping_method"
                          checked={active}
                          onChange={() => setShippingMethodId(id)}
                        />
                        <div>
                          <p className="font-semibold text-foreground">{String(m.name)}</p>
                          <p className="text-xs text-muted-foreground">
                            {String(m.estimated_days ?? m.description ?? "")}
                          </p>
                        </div>
                      </div>
                      <span className="font-mono font-semibold">
                        {formatMoney(Number(m.price ?? m.flat_fee ?? 0), config.currency)}
                      </span>
                    </label>
                  );
                })
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>4. Payment Method</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-2">
                {paymentMethods.map((method) => (
                  <label
                    key={method.id}
                    className={`flex cursor-pointer items-start gap-3 rounded-xl border p-4 text-sm transition-colors ${
                      paymentMethod === method.id
                        ? "border-primary bg-primary-soft/30"
                        : "border-border hover:bg-surface-subtle/40"
                    }`}
                  >
                    <input
                      type="radio"
                      name="payment_method"
                      checked={paymentMethod === method.id}
                      onChange={() => setPaymentMethod(method.id)}
                      className="mt-1"
                    />
                    {method.id !== "cod" ? (
                      <PluginBrandIcon slug={method.id} size="sm" />
                    ) : null}
                    <div>
                      <p className="font-semibold text-foreground">{method.label}</p>
                      <p className="text-xs text-muted-foreground">{method.description}</p>
                    </div>
                  </label>
                ))}
              </div>

              {/* bKash Personal Send Money Instructions + TrxID Form */}
              {paymentMethod === "bkash_personal" && selectedPayment?.meta ? (
                <div className="rounded-xl border border-pink-500/30 bg-pink-500/5 p-4 space-y-4">
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="space-y-1.5 text-xs">
                      <p className="font-semibold text-pink-700 dark:text-pink-400 uppercase tracking-wider text-[11px]">
                        bKash {selectedPayment.meta.account_type === "agent" ? "Agent (Cash Out)" : "Personal (Send Money)"}
                      </p>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-base font-bold text-foreground">
                          {selectedPayment.meta.phone_number}
                        </span>
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => {
                            navigator.clipboard?.writeText(
                              selectedPayment.meta?.phone_number ?? ""
                            );
                            toast.success("bKash number copied!");
                          }}
                          className="h-7 gap-1 px-2 text-xs"
                        >
                          <Copy className="h-3 w-3" /> Copy
                        </Button>
                      </div>
                      <p className="text-muted-foreground">
                        Send exact amount{" "}
                        <strong className="font-mono text-foreground">
                          {formatMoney(payableTotal, config.currency)}
                        </strong>
                        {bkashExtraFee > 0
                          ? ` (includes ${bkashFeePct}% fee: ${formatMoney(bkashExtraFee, config.currency)})`
                          : ""}
                      </p>
                      {selectedPayment.meta.instructions ? (
                        <p className="text-muted-foreground pt-1">
                          {selectedPayment.meta.instructions}
                        </p>
                      ) : null}
                    </div>

                    {selectedPayment.meta.qr_image_url ? (
                      <img
                        src={selectedPayment.meta.qr_image_url}
                        alt="Scan bKash QR"
                        className="h-24 w-24 rounded-lg border border-border bg-white p-1 object-contain"
                      />
                    ) : null}
                  </div>

                  <div className="grid gap-3 border-t border-pink-500/20 pt-3 sm:grid-cols-2">
                    <div className="space-y-1">
                      <Label htmlFor="bkash-sender" className="text-xs">
                        Your bKash Sender Number *
                      </Label>
                      <Input
                        id="bkash-sender"
                        required
                        value={bkashSenderNumber}
                        onChange={(e) => setBkashSenderNumber(e.target.value)}
                        placeholder="017XXXXXXXX"
                        className="font-mono"
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="bkash-trx" className="text-xs">
                        bKash Transaction ID (TrxID) *
                      </Label>
                      <Input
                        id="bkash-trx"
                        required
                        value={bkashTrxId}
                        onChange={(e) => setBkashTrxId(e.target.value)}
                        placeholder="e.g. 9G5H2K8P1Q"
                        className="font-mono uppercase"
                      />
                    </div>
                  </div>
                </div>
              ) : null}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4 lg:col-span-4">
          <CheckoutSummary
            subtotal={subtotal}
            shipping={shippingFee + bkashExtraFee}
            currency={config.currency}
          />
          {bkashExtraFee > 0 ? (
            <p className="text-right text-xs text-muted-foreground">
              Includes bKash {bkashFeePct}% cash-out fee ({formatMoney(bkashExtraFee, config.currency)})
            </p>
          ) : null}
          <Button
            type="submit"
            size="lg"
            disabled={submitting || items.length === 0}
            className="w-full gap-2"
          >
            <Lock className="h-4 w-4" />
            {submitting ? "Processing order..." : "Place Order"}
          </Button>
          <p className="flex items-center justify-center gap-1.5 text-center text-[11px] text-muted-foreground">
            <WifiOff className="h-3.5 w-3.5" />
            Orders require a live connection and server verification.
          </p>
        </div>
      </form>
    </div>
  );
}
