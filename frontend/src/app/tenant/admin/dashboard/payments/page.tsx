"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowUpRight, Banknote, Plug, Settings2 } from "lucide-react";
import {
  integrationsApi,
  type TenantPluginItem,
} from "@/lib/api/modules/integrations.api";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { queryKeys } from "@/lib/api/query-keys";
import { useTenantAccess } from "@/lib/auth/use-tenant-access";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Skeleton } from "@/components/ui/skeleton";
import { PluginBrandIcon } from "@/components/integrations/plugin-brand-icon";
import {
  PluginModeBadge,
  PluginStateBadge,
} from "@/components/integrations/plugin-status-badge";
import { TenantPluginDrawer } from "@/components/integrations/tenant-plugin-drawer";

export default function TenantPaymentsPage() {
  const queryClient = useQueryClient();
  const { hasFeature, can, access } = useTenantAccess();
  const [selectedSlug, setSelectedSlug] = useState<string | null>(null);

  const canViewIntegrations =
    hasFeature("integrations") && can("integrations", "view");
  const isReadOnly = Boolean(access?.is_read_only);

  const { data: sfSettings, isLoading: loadingSf } = useQuery({
    queryKey: queryKeys.ecommerce.adminStorefront,
    queryFn: () => storefrontApi.getAdminStorefront(),
  });

  const { data: integrationsData, isLoading: loadingInt } = useQuery({
    queryKey: queryKeys.integrations.tenantList,
    queryFn: () => integrationsApi.listTenant(),
    enabled: canViewIntegrations,
  });

  const codMut = useMutation({
    mutationFn: (enabled: boolean) =>
      storefrontApi.updateAdminStorefront({ cod_enabled: enabled }),
    onSuccess: (_, enabled) => {
      toast.success(
        enabled ? "Cash on Delivery enabled." : "Cash on Delivery disabled."
      );
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminStorefront });
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.config });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Failed to update COD setting."),
  });

  const togglePluginMut = useMutation({
    mutationFn: ({ slug, enabled }: { slug: string; enabled: boolean }) =>
      integrationsApi.updateTenantConfig(slug, { is_enabled: enabled }),
    onSuccess: () => {
      toast.success("Payment gateway status updated.");
      queryClient.invalidateQueries({ queryKey: queryKeys.integrations.tenantList });
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.config });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Failed to update gateway."),
  });

  const paymentPlugins = (integrationsData?.items ?? []).filter(
    (p) => p.category === "payment"
  );
  const selectedPlugin: TenantPluginItem | null =
    paymentPlugins.find((p) => p.slug === selectedSlug) ?? null;

  const codEnabled = Boolean(sfSettings?.cod_enabled ?? true);

  return (
    <TenantPermissionGate feature="storefront" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Storefront Payment Methods"
          description="Manage Cash on Delivery and third-party payment gateway plugins enabled for your storefront checkout."
          actions={
            canViewIntegrations ? (
              <Link href="/dashboard/integrations?category=payment">
                <Button size="sm" variant="outline" className="gap-1.5">
                  <Plug className="h-3.5 w-3.5" /> Open Integrations Hub
                  <ArrowUpRight className="h-3.5 w-3.5" />
                </Button>
              </Link>
            ) : null
          }
        />

        {/* Built-in Cash on Delivery */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between gap-4 space-y-0">
            <div className="flex items-center gap-3">
              <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-primary/25 bg-primary/10 text-primary">
                <Banknote className="h-5 w-5" />
              </div>
              <div>
                <CardTitle className="text-sm font-semibold">Cash on Delivery (COD)</CardTitle>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  Built-in payment method allowing shoppers to pay in cash upon delivery.
                </p>
              </div>
            </div>
            {loadingSf ? (
              <Skeleton className="h-5 w-10" />
            ) : (
              <Switch
                checked={codEnabled}
                disabled={isReadOnly || !can("storefront", "edit") || codMut.isPending}
                onCheckedChange={(v) => codMut.mutate(v)}
                aria-label="Toggle Cash on Delivery"
              />
            )}
          </CardHeader>
        </Card>

        {/* Entitled Payment Plugins */}
        {canViewIntegrations ? (
          <div className="space-y-3">
            <div>
              <h2 className="text-sm font-semibold text-foreground">
                Third-Party Payment Gateways
              </h2>
              <p className="text-xs text-muted-foreground">
                Powered by your workspace&apos;s encrypted Integrations Hub (strictly tenant-owned credentials).
              </p>
            </div>

            {loadingInt ? (
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                {[1, 2].map((n) => (
                  <Skeleton key={n} className="h-44 w-full rounded-xl" />
                ))}
              </div>
            ) : paymentPlugins.length === 0 ? (
              <Card>
                <CardContent className="py-10 text-center text-xs text-muted-foreground">
                  No third-party payment gateway plugins are currently enabled for your workspace.
                </CardContent>
              </Card>
            ) : (
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                {paymentPlugins.map((plugin) => (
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
                                isEnabled={plugin.config.is_enabled}
                                isConfigured={plugin.config.is_configured}
                              />
                              <PluginModeBadge
                                isSandbox={plugin.config.is_sandbox}
                                supportsSandbox={plugin.supports_sandbox}
                              />
                            </div>
                          </div>
                        </div>
                        <Switch
                          checked={plugin.config.is_enabled}
                          disabled={!plugin.can_edit || togglePluginMut.isPending}
                          onCheckedChange={(checked) =>
                            togglePluginMut.mutate({ slug: plugin.slug, enabled: checked })
                          }
                          aria-label={`Toggle ${plugin.name}`}
                        />
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {plugin.short_description}
                      </p>
                    </CardHeader>
                    <CardContent className="pt-0">
                      <Button
                        size="sm"
                        variant={plugin.config.is_configured ? "outline" : "default"}
                        onClick={() => setSelectedSlug(plugin.slug)}
                        className="w-full gap-1.5 text-xs"
                      >
                        <Settings2 className="h-3.5 w-3.5" />
                        {plugin.config.is_configured ? "Manage Credentials" : "Configure Gateway"}
                      </Button>
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}
          </div>
        ) : null}

        <TenantPluginDrawer
          plugin={selectedPlugin}
          onClose={() => setSelectedSlug(null)}
        />
      </div>
    </TenantPermissionGate>
  );
}
