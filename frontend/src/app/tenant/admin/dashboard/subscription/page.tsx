"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { CreditCard, Download } from "lucide-react";
import { subscriptionsApi } from "@/lib/api/modules/subscriptions.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { formatDate, formatMoney } from "@/lib/utils/format";

export default function TenantSubscriptionPage() {
  const [billingCycle, setBillingCycle] = useState<"monthly" | "yearly">("monthly");
  const [couponCode, setCouponCode] = useState("");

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

  const upgradeMut = useMutation({
    mutationFn: (packageId: string) =>
      subscriptionsApi.initiateChange({
        package_id: packageId,
        billing_cycle: billingCycle,
        coupon_code: couponCode.trim() || undefined,
      }),
    onSuccess: (res) => {
      const gatewayUrl = res.gateway_url ?? res.payment_url ?? res.redirect_url;
      if (typeof gatewayUrl === "string" && gatewayUrl.startsWith("http")) {
        window.location.href = gatewayUrl;
        return;
      }
      toast.success("Subscription change initiated.");
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not change plan."),
  });

  const sub = (summary?.subscription as Record<string, unknown> | undefined) ?? summary ?? {};

  return (
    <div className="space-y-6">
      <PageHeader
        title="Subscription & Billing"
        description="Manage your active plan, limits, upgrade checkout, and downloadable PDF invoices."
      />

      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle className="flex items-center gap-2">
            <CreditCard className="h-4 w-4 text-primary" /> Current Plan
          </CardTitle>
          <StatusBadge status={String(sub.status ?? "active")} />
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-3 text-sm">
          <div>
            <p className="text-xs text-muted-foreground">Package</p>
            <p className="mt-1 font-heading text-lg font-bold text-foreground">
              {String(sub.package_name ?? sub.plan_name ?? "Active Plan")}
            </p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Billing Cycle</p>
            <p className="mt-1 capitalize font-medium text-foreground">
              {String(sub.billing_cycle ?? "monthly")}
            </p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Period End</p>
            <p className="mt-1 font-medium text-foreground">
              {formatDate(sub.current_period_end as string | undefined)}
            </p>
          </div>
        </CardContent>
      </Card>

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

      <div className="grid gap-4 md:grid-cols-3">
        {(packages?.items ?? []).map((pkg) => {
          const isCustom = pkg.pricing_model === "custom" || pkg.is_self_service === false;
          const price =
            billingCycle === "yearly"
              ? Number(pkg.price_yearly ?? pkg.yearly_price ?? 0)
              : Number(pkg.price_monthly ?? pkg.monthly_price ?? 0);
          return (
            <Card key={String(pkg.id)}>
              <CardHeader>
                <CardTitle>{String(pkg.name)}</CardTitle>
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
                    disabled={upgradeMut.isPending}
                    onClick={() => upgradeMut.mutate(String(pkg.id))}
                  >
                    Switch to {String(pkg.name)}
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
            <p className="py-6 text-center text-sm text-muted-foreground">No invoices generated yet.</p>
          ) : (
            <div className="divide-y divide-border">
              {(invoices?.items ?? []).map((inv) => (
                <div key={String(inv.id)} className="flex items-center justify-between py-3 text-sm">
                  <div>
                    <p className="font-mono font-semibold text-foreground">
                      {String(inv.invoice_number ?? inv.id)}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {formatDate(inv.created_at as string | undefined)}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <StatusBadge status={String(inv.status ?? "paid")} />
                    <span className="font-mono font-semibold">
                      {formatMoney(Number(inv.amount ?? inv.total ?? 0))}
                    </span>
                    <Button
                      size="icon"
                      variant="ghost"
                      onClick={() =>
                        subscriptionsApi.downloadInvoicePdf(
                          String(inv.id),
                          String(inv.invoice_number ?? "")
                        )
                      }
                      aria-label="Download invoice PDF"
                    >
                      <Download className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
