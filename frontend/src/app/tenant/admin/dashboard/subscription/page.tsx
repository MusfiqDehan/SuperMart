"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  CheckCircle2,
  Copy,
  CreditCard,
  Download,
  Lock,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { subscriptionsApi } from "@/lib/api/modules/subscriptions.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { sanitizeExternalUrl } from "@/lib/security/sanitize-url";
import { PageHeader } from "@/components/dashboard/page-header";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { PluginBrandIcon } from "@/components/integrations/plugin-brand-icon";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { formatDate, formatMoney } from "@/lib/utils/format";

interface SubscriptionPaymentMethod {
  id: "stripe" | "sslcommerz" | "bkash_merchant" | "bkash_personal" | string;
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

const GATEWAY_LABELS: Record<string, string> = {
  stripe: "Stripe",
  sslcommerz: "SSLCommerz",
  bkash_merchant: "bKash Merchant",
  bkash_personal: "bKash Personal",
  manual: "Manual / Free",
};

export default function TenantSubscriptionPage() {
  const queryClient = useQueryClient();
  const searchParams = useSearchParams();
  const paymentOutcome = searchParams.get("payment");

  const [billingCycle, setBillingCycle] = useState<"monthly" | "yearly">("monthly");
  const [couponCode, setCouponCode] = useState("");
  const [checkoutPkg, setCheckoutPkg] = useState<Record<string, unknown> | null>(null);
  const [selectedGateway, setSelectedGateway] = useState<string>("");
  const [bkashSenderNumber, setBkashSenderNumber] = useState("");
  const [bkashTrxId, setBkashTrxId] = useState("");

  const { data: summary } = useQuery({
    queryKey: queryKeys.tenant.subscription,
    queryFn: () => subscriptionsApi.getSummary(),
  });

  const { data: packages } = useQuery({
    queryKey: queryKeys.public.packages,
    queryFn: () => subscriptionsApi.listPublicPackages(),
  });

  const { data: invoices } = useQuery({
    queryKey: queryKeys.tenant.subscriptionInvoices,
    queryFn: () => subscriptionsApi.listInvoices(),
  });

  useEffect(() => {
    if (!paymentOutcome) return;
    queryClient.invalidateQueries({ queryKey: queryKeys.tenant.subscription });
    queryClient.invalidateQueries({ queryKey: queryKeys.tenant.subscriptionInvoices });
  }, [paymentOutcome, queryClient]);

  const availableMethods = useMemo<SubscriptionPaymentMethod[]>(() => {
    const raw = summary?.available_payment_methods;
    return Array.isArray(raw) ? (raw as SubscriptionPaymentMethod[]) : [];
  }, [summary]);

  useEffect(() => {
    const first = availableMethods[0];
    if (first && !availableMethods.some((m) => m.id === selectedGateway)) {
      setSelectedGateway(first.id);
    }
  }, [availableMethods, selectedGateway]);

  const upgradeMut = useMutation({
    mutationFn: (payload: {
      package_slug: string;
      gateway_slug?: string;
      bkash_sender_number?: string;
      bkash_trx_id?: string;
    }) =>
      subscriptionsApi.initiateChange({
        package_slug: payload.package_slug,
        billing_cycle: billingCycle,
        coupon_code: couponCode.trim() || undefined,
        gateway_slug: payload.gateway_slug || undefined,
        bkash_sender_number: payload.bkash_sender_number || undefined,
        bkash_trx_id: payload.bkash_trx_id || undefined,
      }),
    onSuccess: (res) => {
      const gatewayUrl = sanitizeExternalUrl(
        res.gateway_url ?? res.payment_url ?? res.redirect_url
      );
      if (gatewayUrl) {
        window.location.href = gatewayUrl;
        return;
      }
      setCheckoutPkg(null);
      setBkashSenderNumber("");
      setBkashTrxId("");
      queryClient.invalidateQueries({ queryKey: queryKeys.tenant.subscription });
      queryClient.invalidateQueries({ queryKey: queryKeys.tenant.subscriptionInvoices });
      if (res.gateway_slug === "bkash_personal") {
        toast.success(
          "bKash payment submitted! Your plan will activate once Platform Admin verifies the TrxID."
        );
      } else {
        toast.success("Subscription updated.");
      }
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not change plan."),
  });

  const subsArray = Array.isArray(summary?.subscriptions)
    ? (summary.subscriptions as Array<Record<string, unknown>>)
    : [];
  const activeSub =
    subsArray.find((s) => s.status === "active" || s.status === "trial") ??
    subsArray[0] ??
    {};
  const currency = String(summary?.currency ?? "USD");

  const activeMethod = availableMethods.find((m) => m.id === selectedGateway);
  const checkoutPrice = checkoutPkg
    ? billingCycle === "yearly"
      ? Number(checkoutPkg.price_yearly ?? checkoutPkg.yearly_price ?? 0)
      : Number(checkoutPkg.price_monthly ?? checkoutPkg.monthly_price ?? 0)
    : 0;
  const bkashFeePct =
    selectedGateway === "bkash_personal"
      ? Number(activeMethod?.meta?.extra_charge_percent ?? 0)
      : 0;
  const bkashExtraFee =
    bkashFeePct > 0
      ? Math.round(((checkoutPrice * bkashFeePct) / 100) * 100) / 100
      : 0;
  const checkoutTotal = checkoutPrice + bkashExtraFee;

  function handleSelectPlan(pkg: Record<string, unknown>) {
    const price =
      billingCycle === "yearly"
        ? Number(pkg.price_yearly ?? pkg.yearly_price ?? 0)
        : Number(pkg.price_monthly ?? pkg.monthly_price ?? 0);
    if (price <= 0) {
      upgradeMut.mutate({ package_slug: String(pkg.slug) });
      return;
    }
    setCheckoutPkg(pkg);
  }

  function handleConfirmCheckout(e: React.FormEvent) {
    e.preventDefault();
    if (!checkoutPkg) return;
    if (availableMethods.length === 0) {
      toast.error("No online payment gateway is currently configured by the platform.");
      return;
    }
    if (selectedGateway === "bkash_personal") {
      if (!bkashSenderNumber.trim() || !bkashTrxId.trim()) {
        toast.error("Enter your bKash Sender Number and Transaction ID (TrxID).");
        return;
      }
    }
    upgradeMut.mutate({
      package_slug: String(checkoutPkg.slug),
      gateway_slug: selectedGateway,
      bkash_sender_number:
        selectedGateway === "bkash_personal" ? bkashSenderNumber.trim() : undefined,
      bkash_trx_id:
        selectedGateway === "bkash_personal" ? bkashTrxId.trim() : undefined,
    });
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Subscription & Billing"
        description="Manage your active plan, limits, upgrade checkout across Platform payment gateways, and downloadable PDF invoices."
      />

      {paymentOutcome ? (
        <div
          className={`flex items-start gap-2.5 rounded-xl border p-4 text-xs ${
            paymentOutcome === "success"
              ? "border-success/35 bg-success/10 text-success"
              : "border-destructive/35 bg-destructive/10 text-destructive"
          }`}
        >
          {paymentOutcome === "success" ? (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          ) : (
            <XCircle className="mt-0.5 h-4 w-4 shrink-0" />
          )}
          <div>
            <p className="font-semibold">
              {paymentOutcome === "success"
                ? "Subscription payment completed!"
                : paymentOutcome === "cancelled"
                  ? "Subscription checkout was cancelled."
                  : "Subscription payment could not be verified."}
            </p>
            <p className="mt-0.5 opacity-90">
              {paymentOutcome === "success"
                ? "Your plan and feature limits have been updated."
                : "No charge was applied to your active subscription. You can try again anytime."}
            </p>
          </div>
        </div>
      ) : null}

      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle className="flex items-center gap-2">
            <CreditCard className="h-4 w-4 text-primary" /> Current Plan
          </CardTitle>
          <StatusBadge status={String(activeSub.status ?? summary?.status ?? "active")} />
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-3 text-sm">
          <div>
            <p className="text-xs text-muted-foreground">Package</p>
            <p className="mt-1 font-heading text-lg font-bold text-foreground">
              {String(activeSub.package_name ?? "Active Plan")}
            </p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Billing Cycle</p>
            <p className="mt-1 capitalize font-medium text-foreground">
              {String(activeSub.billing_cycle ?? "monthly")}
            </p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Period End</p>
            <p className="mt-1 font-medium text-foreground">
              {formatDate(activeSub.current_period_end as string | undefined)}
            </p>
          </div>
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="space-y-1">
            <Label htmlFor="sub-cycle">Billing Cycle</Label>
            <Select
              id="sub-cycle"
              value={billingCycle}
              onChange={(e) => setBillingCycle(e.target.value as "monthly" | "yearly")}
              className="w-40"
            >
              <option value="monthly">Monthly</option>
              <option value="yearly">Yearly</option>
            </Select>
          </div>
          <div className="space-y-1">
            <Label htmlFor="sub-coupon">Promo Coupon (optional)</Label>
            <Input
              id="sub-coupon"
              value={couponCode}
              onChange={(e) => setCouponCode(e.target.value.toUpperCase())}
              placeholder="LAUNCH20"
              className="w-48"
            />
          </div>
        </div>

        {availableMethods.length > 0 ? (
          <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
            <span>Accepted payment gateways:</span>
            {availableMethods.map((m) => (
              <span
                key={m.id}
                className="inline-flex items-center gap-1 rounded-md border border-border bg-surface-subtle px-2 py-0.5 font-medium text-foreground"
              >
                {GATEWAY_LABELS[m.id] ?? m.label}
              </span>
            ))}
          </div>
        ) : null}
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        {(packages?.items ?? []).map((pkg) => {
          const isCustom =
            pkg.pricing_model === "custom" || pkg.is_self_service === false;
          const isCurrent = String(activeSub.package_slug ?? "") === String(pkg.slug ?? "");
          const price =
            billingCycle === "yearly"
              ? Number(pkg.price_yearly ?? pkg.yearly_price ?? 0)
              : Number(pkg.price_monthly ?? pkg.monthly_price ?? 0);
          return (
            <Card
              key={String(pkg.id)}
              className={isCurrent ? "border-primary/50 bg-primary-soft/15" : undefined}
            >
              <CardHeader className="flex flex-row items-center justify-between gap-2">
                <CardTitle>{String(pkg.name)}</CardTitle>
                {isCurrent ? (
                  <span className="rounded-full bg-primary/15 px-2 py-0.5 text-[10px] font-semibold text-primary">
                    Current
                  </span>
                ) : null}
              </CardHeader>
              <CardContent className="space-y-4">
                <p className="font-heading text-2xl font-bold">
                  {isCustom ? "Custom" : formatMoney(price)}
                  {!isCustom ? (
                    <span className="text-xs font-normal text-muted-foreground">
                      /{billingCycle === "yearly" ? "yr" : "mo"}
                    </span>
                  ) : null}
                </p>
                <p className="text-xs text-muted-foreground">
                  {String(pkg.description ?? "")}
                </p>
                {isCustom ? (
                  <Link href="/contact" className="block">
                    <Button variant="outline" className="w-full">
                      Contact Sales
                    </Button>
                  </Link>
                ) : (
                  <Button
                    className="w-full"
                    variant={isCurrent ? "outline" : "default"}
                    disabled={upgradeMut.isPending}
                    onClick={() => handleSelectPlan(pkg)}
                  >
                    {isCurrent ? `Renew ${String(pkg.name)}` : `Switch to ${String(pkg.name)}`}
                  </Button>
                )}
              </CardContent>
            </Card>
          );
        })}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Subscription Invoices</CardTitle>
        </CardHeader>
        <CardContent>
          {(invoices?.items ?? []).length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">
              No invoices generated yet.
            </p>
          ) : (
            <div className="divide-y divide-border">
              {(invoices?.items ?? []).map((inv) => {
                const mp = inv.manual_payment as
                  | { sender_number?: string; trx_id?: string }
                  | null
                  | undefined;
                const gwSlug = String(inv.gateway_slug ?? "");
                return (
                  <div
                    key={String(inv.id)}
                    className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm"
                  >
                    <div className="space-y-0.5">
                      <div className="flex items-center gap-2">
                        <p className="font-mono font-semibold text-foreground">
                          {String(inv.tran_id ?? inv.invoice_number ?? inv.id)}
                        </p>
                        {gwSlug ? (
                          <span className="rounded bg-surface-subtle px-1.5 py-0.5 text-[11px] font-medium text-muted-foreground border border-border">
                            {GATEWAY_LABELS[gwSlug] ?? gwSlug}
                          </span>
                        ) : null}
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {String(inv.package_slug ?? "").toUpperCase()} ·{" "}
                        {String(inv.billing_cycle ?? "monthly")} ·{" "}
                        {formatDate(inv.created_at as string | undefined)}
                      </p>
                      {mp?.trx_id ? (
                        <p className="text-[11px] text-pink-600 dark:text-pink-400">
                          bKash {mp.sender_number} · TrxID:{" "}
                          <span className="font-mono font-semibold">{mp.trx_id}</span>
                        </p>
                      ) : null}
                    </div>
                    <div className="flex items-center gap-3">
                      <StatusBadge status={String(inv.status ?? "pending")} />
                      <span className="font-mono font-semibold">
                        {formatMoney(
                          Number(inv.amount ?? inv.total ?? 0),
                          String(inv.currency ?? currency)
                        )}
                      </span>
                      <Button
                        size="icon"
                        variant="ghost"
                        onClick={() =>
                          subscriptionsApi.downloadInvoicePdf(
                            String(inv.id),
                            String(inv.tran_id ?? inv.invoice_number ?? "")
                          )
                        }
                        aria-label="Download invoice PDF"
                      >
                        <Download className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Subscription Checkout Gateway Selector Modal */}
      <Dialog
        open={Boolean(checkoutPkg)}
        onClose={() => setCheckoutPkg(null)}
        title={checkoutPkg ? `Upgrade to ${String(checkoutPkg.name)}` : "Subscription Checkout"}
        description={`${billingCycle === "yearly" ? "Yearly" : "Monthly"} plan · ${formatMoney(checkoutPrice)}${couponCode.trim() ? ` · Coupon: ${couponCode.trim()}` : ""}`}
        maxWidthClass="max-w-xl"
      >
        <form onSubmit={handleConfirmCheckout} className="space-y-4">
          {availableMethods.length === 0 ? (
            <div className="flex items-start gap-2.5 rounded-xl border border-warning/35 bg-warning/10 p-4 text-xs text-warning">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p className="font-semibold">No subscription payment gateway configured</p>
                <p className="mt-0.5 opacity-90">
                  Please ask the Platform Administrator to configure and enable Stripe,
                  SSLCommerz, bKash Merchant, or bKash Personal for SaaS subscription billing.
                </p>
              </div>
            </div>
          ) : (
            <>
              <div className="space-y-2">
                <Label className="text-xs font-semibold">Choose Payment Method</Label>
                <div className="grid gap-2.5">
                  {availableMethods.map((method) => {
                    const active = selectedGateway === method.id;
                    return (
                      <label
                        key={method.id}
                        className={`flex cursor-pointer items-center gap-3 rounded-xl border p-3.5 text-sm transition-colors ${
                          active
                            ? "border-primary bg-primary-soft/25"
                            : "border-border hover:bg-surface-subtle/40"
                        }`}
                      >
                        <input
                          type="radio"
                          name="sub_gateway"
                          checked={active}
                          onChange={() => setSelectedGateway(method.id)}
                        />
                        <PluginBrandIcon slug={method.id} size="sm" />
                        <div className="min-w-0">
                          <p className="font-semibold text-foreground text-xs">{method.label}</p>
                          <p className="text-[11px] text-muted-foreground">
                            {method.description}
                          </p>
                        </div>
                      </label>
                    );
                  })}
                </div>
              </div>

              {selectedGateway === "bkash_personal" && activeMethod?.meta ? (
                <div className="rounded-xl border border-pink-500/30 bg-pink-500/5 p-4 space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="space-y-1 text-xs">
                      <p className="font-semibold text-pink-700 dark:text-pink-400 uppercase tracking-wider text-[11px]">
                        Platform bKash{" "}
                        {activeMethod.meta.account_type === "agent"
                          ? "Agent (Cash Out)"
                          : "Personal (Send Money)"}
                      </p>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-base font-bold text-foreground">
                          {activeMethod.meta.phone_number}
                        </span>
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => {
                            navigator.clipboard?.writeText(
                              activeMethod.meta?.phone_number ?? ""
                            );
                            toast.success("bKash number copied!");
                          }}
                          className="h-7 gap-1 px-2 text-xs"
                        >
                          <Copy className="h-3 w-3" /> Copy
                        </Button>
                      </div>
                      <p className="text-muted-foreground">
                        Send{" "}
                        <strong className="font-mono text-foreground">
                          {formatMoney(checkoutTotal)}
                        </strong>
                        {bkashExtraFee > 0
                          ? ` (includes ${bkashFeePct}% fee: ${formatMoney(bkashExtraFee)})`
                          : ""}
                      </p>
                      {activeMethod.meta.instructions ? (
                        <p className="text-muted-foreground pt-1">
                          {activeMethod.meta.instructions}
                        </p>
                      ) : null}
                    </div>
                    {activeMethod.meta.qr_image_url ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={activeMethod.meta.qr_image_url}
                        alt="Platform bKash QR"
                        className="h-24 w-24 rounded-lg border border-border bg-white p-1 object-contain"
                      />
                    ) : null}
                  </div>
                  <div className="grid gap-3 border-t border-pink-500/20 pt-3 sm:grid-cols-2">
                    <div className="space-y-1">
                      <Label htmlFor="sub-bkash-sender" className="text-xs">
                        Your bKash Sender Number *
                      </Label>
                      <Input
                        id="sub-bkash-sender"
                        required
                        value={bkashSenderNumber}
                        onChange={(e) => setBkashSenderNumber(e.target.value)}
                        placeholder="017XXXXXXXX"
                        className="font-mono"
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="sub-bkash-trx" className="text-xs">
                        bKash Transaction ID (TrxID) *
                      </Label>
                      <Input
                        id="sub-bkash-trx"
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
            </>
          )}

          <div className="flex justify-end gap-2 border-t border-border pt-4">
            <Button
              type="button"
              variant="outline"
              onClick={() => setCheckoutPkg(null)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={upgradeMut.isPending || availableMethods.length === 0}
              className="gap-1.5"
            >
              <Lock className="h-3.5 w-3.5" />
              {upgradeMut.isPending
                ? "Processing..."
                : selectedGateway === "bkash_personal"
                  ? "Submit Payment for Verification"
                  : `Pay with ${GATEWAY_LABELS[selectedGateway] ?? "Gateway"}`}
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
