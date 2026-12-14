"use client";

import { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, CheckCircle2, Plug, Settings2, ShieldAlert } from "lucide-react";
import {
  integrationsApi,
  type PluginSlug,
} from "@/lib/api/modules/integrations.api";
import { queryKeys } from "@/lib/api/query-keys";
import { usePlatformAccess } from "@/lib/auth/use-platform-access";
import { PageHeader } from "@/components/dashboard/page-header";
import { PlatformPermissionGate } from "@/components/dashboard/permission-gate";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { PluginBrandIcon } from "@/components/integrations/plugin-brand-icon";
import {
  PluginModeBadge,
  PluginStateBadge,
} from "@/components/integrations/plugin-status-badge";
import { PlatformPluginDrawer } from "@/components/integrations/platform-plugin-drawer";

export default function PlatformBillingPage() {
  const { can } = usePlatformAccess();
  const [selectedSlug, setSelectedSlug] = useState<PluginSlug | null>(null);
  const canEditIntegrations = can("platform.integrations", "edit");

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.platform.integrations,
    queryFn: () => integrationsApi.listPlatform(),
  });

  const paymentPlugins = (data?.items ?? []).filter(
    (p) => p.category === "payment" && p.supports_platform_config
  );
  const activeForSubs = paymentPlugins.filter((p) => {
    const pcfg = p.platform_config;
    if (!pcfg?.is_enabled || !pcfg?.is_configured) return false;
    const defaultFlag = p.slug === "sslcommerz" || p.slug === "stripe";
    return Boolean(pcfg.public_config?.is_enabled_for_subscriptions ?? defaultFlag);
  });

  return (
    <PlatformPermissionGate moduleKey="platform.billing" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Platform Billing & Gateways"
          description="Configure encrypted Platform payment integrations (Stripe, SSLCommerz, bKash Merchant, and bKash Personal) used to collect tenant SaaS subscription payments."
          actions={
            <div className="flex items-center gap-2">
              <Link href="/platform/payments">
                <Button size="sm" variant="outline">
                  Subscription Payments Ledger
                </Button>
              </Link>
              <Link href="/platform/integrations">
                <Button size="sm" className="gap-1.5">
                  <Plug className="h-3.5 w-3.5" /> Integrations Hub
                  <ArrowUpRight className="h-3.5 w-3.5" />
                </Button>
              </Link>
            </div>
          }
        />

        {!isLoading ? (
          <div
            className={`flex items-start gap-3 rounded-xl border p-4 text-xs ${
              activeForSubs.length > 0
                ? "border-success/30 bg-success/10 text-success"
                : "border-warning/35 bg-warning/10 text-warning"
            }`}
          >
            {activeForSubs.length > 0 ? (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
            ) : (
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
            )}
            <div>
              <p className="font-semibold">
                {activeForSubs.length > 0
                  ? `${activeForSubs.length} payment gateway${activeForSubs.length === 1 ? "" : "s"} active for SaaS subscription checkout`
                  : "No SaaS subscription payment gateway is active yet"}
              </p>
              <p className="mt-0.5 opacity-90">
                {activeForSubs.length > 0
                  ? `Tenants can pay subscription invoices using: ${activeForSubs.map((p) => p.name).join(", ")}.`
                  : "Configure and enable at least one payment gateway below (with 'Enable for SaaS Subscription Billing' turned on) so tenants can upgrade or renew plans."}
              </p>
            </div>
          </div>
        ) : null}

        <div className="grid gap-4 md:grid-cols-2">
          {isLoading
            ? Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="h-48 w-full rounded-xl" />
              ))
            : paymentPlugins.map((plugin) => {
                const pcfg = plugin.platform_config;
                const defaultFlag =
                  plugin.slug === "sslcommerz" || plugin.slug === "stripe";
                const subBillingOn = Boolean(
                  pcfg?.is_enabled &&
                    pcfg?.is_configured &&
                    (pcfg.public_config?.is_enabled_for_subscriptions ?? defaultFlag)
                );
                return (
                  <Card key={plugin.slug} className="flex flex-col justify-between">
                    <CardHeader className="space-y-3 pb-3">
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex items-center gap-3">
                          <PluginBrandIcon slug={plugin.slug} size="md" />
                          <div>
                            <CardTitle className="text-sm font-semibold">
                              {plugin.name}
                            </CardTitle>
                            <div className="mt-1 flex flex-wrap gap-1.5">
                              <PluginStateBadge
                                isEnabled={Boolean(pcfg?.is_enabled)}
                                isConfigured={Boolean(pcfg?.is_configured)}
                              />
                              <PluginModeBadge
                                isSandbox={Boolean(pcfg?.is_sandbox)}
                                supportsSandbox={plugin.supports_sandbox}
                              />
                              <span
                                className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium ${
                                  subBillingOn
                                    ? "bg-primary/10 text-primary"
                                    : "bg-muted text-muted-foreground"
                                }`}
                              >
                                {subBillingOn ? "SaaS Billing: ON" : "SaaS Billing: OFF"}
                              </span>
                            </div>
                          </div>
                        </div>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {plugin.short_description}
                      </p>
                    </CardHeader>
                    <CardContent className="pt-0">
                      <Button
                        size="sm"
                        variant={pcfg?.is_configured ? "outline" : "default"}
                        onClick={() => setSelectedSlug(plugin.slug)}
                        className="w-full gap-1.5 text-xs"
                      >
                        <Settings2 className="h-3.5 w-3.5" />
                        {pcfg?.is_configured
                          ? "Manage Platform Credentials"
                          : "Configure for SaaS Billing"}
                      </Button>
                    </CardContent>
                  </Card>
                );
              })}
        </div>

        <PlatformPluginDrawer
          slug={selectedSlug}
          canEdit={canEditIntegrations}
          onClose={() => setSelectedSlug(null)}
        />
      </div>
    </PlatformPermissionGate>
  );
}
