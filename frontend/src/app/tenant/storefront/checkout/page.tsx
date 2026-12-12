"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Lock, Truck, WifiOff } from "lucide-react";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { useStorefrontContext } from "@/components/storefront/storefront-shell";
import { useStorefrontCartStore } from "@/stores/storefront-cart.store";
import { CheckoutSummary } from "@/themes/shared/commerce-primitives";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { formatMoney } from "@/lib/utils/format";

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
  const [paymentMethod, setPaymentMethod] = useState<"cod" | "sslcommerz">("cod");
  const [submitting, setSubmitting] = useState(false);

  const { data: shippingData } = useQuery({
    queryKey: queryKeys.ecommerce.shippingMethods,
    queryFn: () => storefrontApi.listShippingMethods(),
  });

  const { data: addressesData } = useQuery({
    queryKey: queryKeys.ecommerce.addresses,
    queryFn: () => storefrontApi.listAddresses(),
    retry: false,
  });

  const shippingMethods = shippingData?.items ?? [];
  const selectedMethod =
    shippingMethods.find((m) => String(m.id) === shippingMethodId) ?? shippingMethods[0];
  const subtotal = items.reduce((s, i) => s + i.unitPrice * i.quantity, 0);
  const rawFee = Number(selectedMethod?.flat_fee ?? 0);
  const freeAbove =
    selectedMethod?.free_above !== null && selectedMethod?.free_above !== undefined
      ? Number(selectedMethod.free_above)
      : null;
  const shippingFee = freeAbove !== null && subtotal >= freeAbove ? 0 : rawFee;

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

    setSubmitting(true);
    try {
      // Sync local cart to server before checkout so quantities and pricing are authoritative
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
        customer_name: customerName,
        customer_email: customerEmail,
        customer_phone: customerPhone,
        shipping_address: `${shippingAddress}${city ? `, ${city}` : ""}`,
        shipping_method_id: selectedMethod ? String(selectedMethod.id) : undefined,
        payment_method: paymentMethod,
        coupon_code: couponCode || undefined,
        notes,
        idempotency_key: idempotencyKey,
      });

      const gatewayUrl = res.gateway_url ?? res.payment_url ?? res.redirect_url;
      if (typeof gatewayUrl === "string" && gatewayUrl.startsWith("http")) {
        clear();
        window.location.href = gatewayUrl;
        return;
      }

      const orderNumber = String(
        res.order_number ??
          (res.order as Record<string, unknown> | undefined)?.order_number ??
          ""
      );
      clear();
      toast.success("Order confirmed!");
      router.push(
        `/store/order?order=${encodeURIComponent(orderNumber)}&status=confirmed`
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
                        setShippingAddress(String(addr.address_line1 ?? addr.street ?? ""));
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
                        {formatMoney(Number(m.flat_fee ?? 0), config.currency)}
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
            <CardContent className="grid gap-3 sm:grid-cols-2">
              {(
                [
                  ["cod", "Cash on Delivery", "Pay when your groceries arrive"],
                  ["sslcommerz", "Online Payment (SSLCommerz)", "Cards, Mobile Banking & Net Banking"],
                ] as const
              ).map(([id, label, desc]) => (
                <label
                  key={id}
                  className={`flex cursor-pointer items-start gap-3 rounded-xl border p-4 text-sm ${
                    paymentMethod === id ? "border-primary bg-primary-soft/30" : "border-border"
                  }`}
                >
                  <input
                    type="radio"
                    name="payment_method"
                    checked={paymentMethod === id}
                    onChange={() => setPaymentMethod(id)}
                    className="mt-1"
                  />
                  <div>
                    <p className="font-semibold text-foreground">{label}</p>
                    <p className="text-xs text-muted-foreground">{desc}</p>
                  </div>
                </label>
              ))}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4 lg:col-span-4">
          <CheckoutSummary
            subtotal={subtotal}
            shipping={shippingFee}
            currency={config.currency}
          />
          <Button type="submit" size="lg" disabled={submitting || items.length === 0} className="w-full gap-2">
            <Lock className="h-4 w-4" />
            {submitting ? "Confirming order..." : "Place Order"}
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
