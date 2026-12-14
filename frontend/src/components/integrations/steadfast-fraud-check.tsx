"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  AlertTriangle,
  CheckCircle2,
  Loader2,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  ShieldQuestion,
  Store,
} from "lucide-react";
import {
  integrationsApi,
  type SteadFastFraudCheckResult,
} from "@/lib/api/modules/integrations.api";
import { queryKeys } from "@/lib/api/query-keys";
import { useTenantAccess } from "@/lib/auth/use-tenant-access";
import { ApiError } from "@/lib/api/errors";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PluginBrandIcon } from "@/components/integrations/plugin-brand-icon";

/**
 * Returns true strictly when SteadFast Courier is entitled via the 4-layer gate
 * AND enabled + configured in this tenant's Integrations Hub.
 */
export function useSteadFastFraudCheckReady(): boolean {
  const { hasFeature, can } = useTenantAccess();
  const entitled =
    hasFeature("integrations") &&
    hasFeature("integration_steadfast") &&
    can("integrations", "view") &&
    can("integration_steadfast", "view");

  const { data } = useQuery({
    queryKey: queryKeys.integrations.tenantList,
    queryFn: () => integrationsApi.listTenant(),
    enabled: entitled,
    staleTime: 60_000,
  });

  if (!entitled) return false;
  const sf = (data?.items ?? []).find((p) => p.slug === "steadfast_courier");
  return Boolean(sf?.config?.is_enabled && sf?.config?.is_configured);
}

const RISK_STYLES: Record<
  SteadFastFraudCheckResult["risk_level"],
  {
    container: string;
    bar: string;
    badge: string;
    Icon: typeof ShieldCheck;
  }
> = {
  low: {
    container: "border-success/35 bg-success/10 text-success",
    bar: "bg-success",
    badge: "bg-success/15 text-success border-success/30",
    Icon: ShieldCheck,
  },
  medium: {
    container: "border-warning/40 bg-warning/10 text-warning",
    bar: "bg-warning",
    badge: "bg-warning/15 text-warning border-warning/35",
    Icon: AlertTriangle,
  },
  high: {
    container: "border-destructive/40 bg-destructive/10 text-destructive",
    bar: "bg-destructive",
    badge: "bg-destructive/15 text-destructive border-destructive/35",
    Icon: ShieldAlert,
  },
  no_history: {
    container: "border-border bg-surface-subtle/60 text-muted-foreground",
    bar: "bg-muted-foreground/40",
    badge: "bg-surface-subtle text-muted-foreground border-border",
    Icon: ShieldQuestion,
  },
};

export function SteadFastFraudResultPanel({
  result,
  onRefresh,
  refreshing,
  compact = false,
}: {
  result: SteadFastFraudCheckResult;
  onRefresh?: () => void;
  refreshing?: boolean;
  compact?: boolean;
}) {
  const style = RISK_STYLES[result.risk_level] ?? RISK_STYLES.no_history;
  const RiskIcon = style.Icon;
  const totalParcels = result.total_parcels ?? 0;
  const totalDelivered = result.total_delivered ?? 0;
  const totalCancelled = result.total_cancelled ?? 0;
  const fraudCount = result.fraud_report_count ?? 0;
  const fraudReports = result.fraud_reports ?? [];
  const ratio =
    typeof result.success_ratio === "number" ? result.success_ratio : null;
  const local = result.local_history;

  return (
    <div className="space-y-3" data-testid="steadfast-fraud-result">
      {/* Risk Header Banner */}
      <div className={`rounded-xl border p-3 ${style.container}`}>
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-start gap-2">
            <RiskIcon className="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <p className="text-xs font-semibold">{result.risk_label}</p>
              <p className="mt-0.5 text-[11px] leading-snug opacity-90">
                {result.recommendation}
              </p>
            </div>
          </div>
          {onRefresh ? (
            <Button
              type="button"
              size="icon"
              variant="ghost"
              disabled={refreshing}
              onClick={onRefresh}
              title="Refresh live from SteadFast"
              className="h-7 w-7 shrink-0"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`}
              />
            </Button>
          ) : null}
        </div>
      </div>

      {/* Delivery Success Rate Meter */}
      <div className="space-y-1.5">
        <div className="flex items-center justify-between text-xs">
          <span className="text-muted-foreground">SteadFast Delivery Success Rate</span>
          <span className="font-mono font-semibold tabular-nums text-foreground">
            {ratio !== null ? `${ratio.toFixed(1)}%` : "No parcels yet"}
          </span>
        </div>
        <div className="h-2 w-full overflow-hidden rounded-full bg-surface-subtle">
          <div
            className={`h-full rounded-full transition-all duration-300 ${style.bar}`}
            style={{ width: `${ratio !== null ? Math.min(100, Math.max(4, ratio)) : 0}%` }}
          />
        </div>
      </div>

      {/* KPI Metrics */}
      <div className="grid grid-cols-3 gap-2 text-center">
        <div className="rounded-lg border border-border bg-card p-2">
          <p className="text-[10px] uppercase tracking-wider text-muted-foreground">
            Total
          </p>
          <p className="mt-0.5 font-mono text-base font-bold tabular-nums text-foreground">
            {totalParcels}
          </p>
        </div>
        <div className="rounded-lg border border-success/25 bg-success/5 p-2">
          <p className="text-[10px] uppercase tracking-wider text-success">
            Delivered
          </p>
          <p className="mt-0.5 font-mono text-base font-bold tabular-nums text-success">
            {totalDelivered}
          </p>
        </div>
        <div className="rounded-lg border border-destructive/25 bg-destructive/5 p-2">
          <p className="text-[10px] uppercase tracking-wider text-destructive">
            Cancelled
          </p>
          <p className="mt-0.5 font-mono text-base font-bold tabular-nums text-destructive">
            {totalCancelled}
          </p>
        </div>
      </div>

      {/* Fraud Reports */}
      {fraudCount > 0 ? (
        <div className="rounded-lg border border-destructive/35 bg-destructive/5 p-2.5 text-xs">
          <p className="font-semibold text-destructive">
            {fraudCount} Merchant Fraud Report{fraudCount === 1 ? "" : "s"} Logged
          </p>
          {!compact && fraudReports.length > 0 ? (
            <ul className="mt-1.5 space-y-1 text-[11px] text-foreground-secondary">
              {fraudReports.slice(0, 5).map((r, i) => (
                <li key={i} className="rounded bg-background/70 px-2 py-1">
                  {r.name ? <strong className="mr-1">{r.name}:</strong> : null}
                  {r.details || "Flagged by merchant"}
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}

      {/* Local Store History */}
      {local && (local.total_orders ?? 0) > 0 ? (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-surface-subtle/40 px-3 py-2 text-[11px]">
          <span className="inline-flex items-center gap-1.5 font-medium text-foreground">
            <Store className="h-3.5 w-3.5 text-primary" /> Your Store History
          </span>
          <span className="font-mono tabular-nums text-muted-foreground">
            {local.total_orders ?? 0} orders · {local.fulfilled_orders ?? 0} fulfilled ·{" "}
            {local.cancelled_orders ?? 0} cancelled
          </span>
        </div>
      ) : null}
    </div>
  );
}

/**
 * Embeddable card for Order Detail sidebar showing customer's SteadFast delivery risk.
 */
export function SteadFastFraudCheckCard({ phone }: { phone: string }) {
  const ready = useSteadFastFraudCheckReady();
  const [result, setResult] = useState<SteadFastFraudCheckResult | null>(null);

  const checkMut = useMutation({
    mutationFn: ({ targetPhone, refresh }: { targetPhone: string; refresh?: boolean }) =>
      integrationsApi.checkSteadFastFraud(targetPhone, refresh),
    onSuccess: (data) => setResult(data),
    onError: (err) =>
      toast.error(
        err instanceof ApiError
          ? err.message
          : "Could not fetch SteadFast customer history."
      ),
  });

  if (!ready) return null;

  const cleanPhone = (phone || "").trim();

  return (
    <Card data-testid="steadfast-order-fraud-card">
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2 text-sm">
            <PluginBrandIcon slug="steadfast_courier" size="sm" />
            SteadFast Fraud Check
          </CardTitle>
          {result ? (
            <span className="font-mono text-[11px] text-muted-foreground">
              {result.phone}
            </span>
          ) : null}
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        {!cleanPhone ? (
          <p className="text-xs text-muted-foreground">
            No customer phone number recorded on this order.
          </p>
        ) : result ? (
          <SteadFastFraudResultPanel
            result={result}
            refreshing={checkMut.isPending}
            onRefresh={() =>
              checkMut.mutate({ targetPhone: cleanPhone, refresh: true })
            }
          />
        ) : (
          <div className="space-y-2.5">
            <p className="text-xs text-muted-foreground">
              Screen <span className="font-mono font-medium text-foreground">{cleanPhone}</span>{" "}
              against SteadFast&apos;s delivery history to spot high-return COD buyers before
              dispatch.
            </p>
            <Button
              size="sm"
              variant="outline"
              disabled={checkMut.isPending}
              onClick={() => checkMut.mutate({ targetPhone: cleanPhone })}
              className="w-full gap-1.5 text-xs"
            >
              {checkMut.isPending ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <ShieldCheck className="h-3.5 w-3.5 text-primary" />
              )}
              {checkMut.isPending ? "Checking SteadFast..." : "Check Delivery History"}
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

/**
 * Modal for checking any customer mobile number from Orders List or Customers Directory.
 */
export function SteadFastFraudCheckModal({
  open,
  initialPhone = "",
  onClose,
}: {
  open: boolean;
  initialPhone?: string;
  onClose: () => void;
}) {
  const [phoneInput, setPhoneInput] = useState(initialPhone);
  const [result, setResult] = useState<SteadFastFraudCheckResult | null>(null);

  const checkMut = useMutation({
    mutationFn: ({ targetPhone, refresh }: { targetPhone: string; refresh?: boolean }) =>
      integrationsApi.checkSteadFastFraud(targetPhone, refresh),
    onSuccess: (data) => setResult(data),
    onError: (err) =>
      toast.error(
        err instanceof ApiError
          ? err.message
          : "Could not check SteadFast customer history."
      ),
  });

  useEffect(() => {
    if (!open) return;
    const trimmed = initialPhone.trim();
    setPhoneInput(trimmed);
    setResult(null);
    if (trimmed) {
      checkMut.mutate({ targetPhone: trimmed });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, initialPhone]);

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="SteadFast Customer Fraud Check"
      description="Look up SteadFast delivery & cancellation history by 11-digit Bangladesh mobile number."
      maxWidthClass="max-w-lg"
    >
      <div className="space-y-4">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!phoneInput.trim()) return;
            checkMut.mutate({ targetPhone: phoneInput.trim() });
          }}
          className="flex gap-2"
        >
          <Input
            value={phoneInput}
            onChange={(e) => setPhoneInput(e.target.value)}
            placeholder="017XXXXXXXX"
            className="font-mono"
            required
          />
          <Button type="submit" disabled={checkMut.isPending} className="gap-1.5 shrink-0">
            {checkMut.isPending ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Search className="h-4 w-4" />
            )}
            Check
          </Button>
        </form>

        {checkMut.isPending && !result ? (
          <div className="flex items-center justify-center gap-2 py-8 text-xs text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin text-primary" />
            Querying SteadFast delivery network...
          </div>
        ) : result ? (
          <SteadFastFraudResultPanel
            result={result}
            refreshing={checkMut.isPending}
            onRefresh={() =>
              checkMut.mutate({ targetPhone: result.phone, refresh: true })
            }
          />
        ) : (
          <div className="rounded-xl border border-dashed border-border py-8 text-center text-xs text-muted-foreground">
            <CheckCircle2 className="mx-auto mb-2 h-6 w-6 text-muted-foreground/50" />
            Enter a customer&apos;s mobile number above to check their delivery success ratio.
          </div>
        )}
      </div>
    </Dialog>
  );
}
