"use client";

import { useState } from "react";
import Link from "next/link";
import { toast } from "sonner";
import { Minus, Plus, ShoppingBag, Tag, Trash2 } from "lucide-react";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { ApiError } from "@/lib/api/errors";
import { useStorefrontContext } from "@/components/storefront/storefront-shell";
import { useStorefrontCartStore } from "@/stores/storefront-cart.store";
import { CheckoutSummary } from "@/themes/shared/commerce-primitives";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { formatMoney } from "@/lib/utils/format";

export default function StorefrontCartPage() {
  const { config } = useStorefrontContext();
  const { items, couponCode, setCouponCode, setQuantity, removeItem, clear } =
    useStorefrontCartStore();
  const [codeInput, setCodeInput] = useState(couponCode ?? "");
  const [discountAmount, setDiscountAmount] = useState(0);
  const [applying, setApplying] = useState(false);

  const subtotal = items.reduce((s, i) => s + i.unitPrice * i.quantity, 0);

  async function applyCoupon(e: React.FormEvent) {
    e.preventDefault();
    if (!codeInput.trim()) return;
    setApplying(true);
    try {
      const res = await storefrontApi.applyCartCoupon(codeInput.trim().toUpperCase());
      setCouponCode(codeInput.trim().toUpperCase());
      setDiscountAmount(Number(res.discount_total ?? res.discount_amount ?? 0));
      toast.success("Coupon applied!");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Invalid or ineligible coupon code.");
    } finally {
      setApplying(false);
    }
  }

  if (items.length === 0) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-20 text-center">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-surface-subtle text-muted-foreground">
          <ShoppingBag className="h-6 w-6" />
        </div>
        <h1 className="mt-4 font-heading text-2xl font-bold">Your cart is empty</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Explore fresh products and add items to your cart.
        </p>
        <Link href="/products" className="mt-6 inline-block">
          <Button>Start Shopping</Button>
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <div className="flex items-center justify-between">
        <h1 className="font-heading text-3xl font-bold">Shopping Cart</h1>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => {
            clear();
            storefrontApi.clearCart().catch(() => {});
          }}
        >
          Clear Cart
        </Button>
      </div>

      <div className="mt-8 grid gap-8 lg:grid-cols-12">
        <div className="space-y-3 lg:col-span-8">
          {items.map((item) => (
            <div
              key={`${item.productId}-${item.variantId ?? ""}`}
              className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-border bg-card p-4"
            >
              <div>
                <p className="font-semibold text-foreground">{item.name}</p>
                <p className="font-mono text-xs text-muted-foreground">
                  {formatMoney(item.unitPrice, config.currency)} each
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  size="icon"
                  variant="outline"
                  className="h-8 w-8"
                  onClick={() => setQuantity(item.productId, item.quantity - 1, item.variantId)}
                >
                  <Minus className="h-3.5 w-3.5" />
                </Button>
                <span className="w-8 text-center font-mono text-sm">{item.quantity}</span>
                <Button
                  size="icon"
                  variant="outline"
                  className="h-8 w-8"
                  onClick={() => setQuantity(item.productId, item.quantity + 1, item.variantId)}
                >
                  <Plus className="h-3.5 w-3.5" />
                </Button>
                <span className="w-24 text-right font-mono text-sm font-bold">
                  {formatMoney(item.unitPrice * item.quantity, config.currency)}
                </span>
                <Button
                  size="icon"
                  variant="ghost"
                  onClick={() => removeItem(item.productId, item.variantId)}
                >
                  <Trash2 className="h-4 w-4 text-destructive" />
                </Button>
              </div>
            </div>
          ))}
        </div>

        <div className="space-y-4 lg:col-span-4">
          <form onSubmit={applyCoupon} className="flex gap-2">
            <Input
              value={codeInput}
              onChange={(e) => setCodeInput(e.target.value.toUpperCase())}
              placeholder="Promo coupon code"
            />
            <Button type="submit" variant="outline" disabled={applying} className="gap-1">
              <Tag className="h-3.5 w-3.5" /> Apply
            </Button>
          </form>

          <CheckoutSummary
            subtotal={subtotal}
            discount={discountAmount}
            currency={config.currency}
          />

          <Link href="/checkout" className="block">
            <Button size="lg" className="w-full">
              Proceed to Checkout
            </Button>
          </Link>
        </div>
      </div>
    </div>
  );
}
