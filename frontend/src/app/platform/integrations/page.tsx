"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  Mail,
  Plug,
  RefreshCw,
  Search,
  Settings2,
  ShieldCheck,
  Sliders,
} from "lucide-react";
import {
  integrationsApi,
  type PluginSlug,
} from "@/lib/api/modules/integrations.api";
import { platformApi } from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { usePlatformAccess } from "@/lib/auth/use-platform-access";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { KpiCard } from "@/components/dashboard/kpi-card";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Skeleton } from "@/components/ui/skeleton";
import { PluginBrandIcon } from "@/components/integrations/plugin-brand-icon";
import {
  PluginModeBadge,
  PluginStateBadge,
} from "@/components/integrations/plugin-status-badge";
import { PlatformPluginDrawer } from "@/components/integrations/platform-plugin-drawer";
import { formatDateTime } from "@/lib/utils/format";

export default function PlatformIntegrationsPage() {
  const queryClient = useQueryClient();
  const { can } = usePlatformAccess();
  const canEdit = can("platform.integrations", "edit");

  const [activeTab, setActiveTab] = useState<string>("all");
  const [search, setSearch] = useState("");
  const [selectedSlug, setSelectedSlug] = useState<PluginSlug | null>(null);

  const {
    data: catalog,
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey: queryKeys.platform.integrations,
    queryFn: () => integrationsApi.listPlatform(),
  });

  const { data: inquiries } = useQuery({
    queryKey: queryKeys.platform.inquiries,
    queryFn: () => platformApi.listInquiries(),
  });

  const toggleGlobalMut = useMutation({
    mutationFn: ({ slug, enabled }: { slug: PluginSlug; enabled: boolean }) =>
      integrationsApi.updatePlatformAccess(slug, { global_enabled: enabled }),
    onSuccess: (_, vars) => {
      toast.success(
        vars.enabled
          ? "Plugin enabled globally."
          : "Plugin disabled globally across all tenants."
      );
      queryClient.invalidateQueries({ queryKey: queryKeys.platform.integrations });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Failed to toggle plugin."),
  });

  const items = useMemo(() => catalog?.items ?? [], [catalog?.items]);
  const categories = useMemo(() => catalog?.categories ?? [], [catalog?.categories]);

  const filteredItems = useMemo(() => {
    const q = search.trim().toLowerCase();
    return items.filter((item) => {
      if (activeTab !== "all" && activeTab !== "inquiries" && item.category !== activeTab) {
        return false;
      }
      if (!q) return true;
      return (
        item.name.toLowerCase().includes(q) ||
        item.short_description.toLowerCase().includes(q) ||
        item.slug.toLowerCase().includes(q)
      );
    });
  }, [items, activeTab, search]);

  const globallyEnabledCount = items.filter((i) => i.global_enabled).length;
  const platformConnectedCount = items.filter(
    (i) => i.supports_platform_config && i.platform_config?.is_configured
  ).length;
  const totalTenantActivations = items.reduce(
    (sum, i) => sum + (i.enabled_tenant_count ?? 0),
    0
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Integrations & Plugins"
        description="Govern third-party service availability across plans and tenants, and manage encrypted platform-level credentials."
      />

      {/* KPI Strip */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          title="Registered Plugins"
          value={String(items.length || 14)}
          subtitle="Auth, SMTP, Payments & Couriers"
          icon={<Plug className="h-4 w-4 text-primary" />}
        />
        <KpiCard
          title="Globally Enabled"
          value={`${globallyEnabledCount} / ${items.length || 7}`}
          subtitle="Available for plan & tenant assignment"
          icon={<ShieldCheck className="h-4 w-4 text-success" />}
        />
        <KpiCard
          title="Platform Services Ready"
          value={`${platformConnectedCount} / 4`}
          subtitle="Google OAuth, Gmail, SSLCommerz, bKash"
          icon={<CheckCircle2 className="h-4 w-4 text-primary" />}
        />
        <KpiCard
          title="Tenant Entitlements"
          value={String(totalTenantActivations)}
          subtitle={`${(inquiries?.items ?? []).length} enterprise inquiries`}
          icon={<Building2 className="h-4 w-4 text-info" />}
        />
      </div>

      {/* Category & Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {[
            { slug: "all", name: `All Plugins (${items.length})` },
            ...categories.map((c) => ({
              slug: c.slug,
              name: `${c.name} (${items.filter((i) => i.category === c.slug).length})`,
            })),
            {
              slug: "inquiries",
              name: `Enterprise Inquiries (${(inquiries?.items ?? []).length})`,
            },
          ].map((pill) => {
            const active = activeTab === pill.slug;
            return (
              <button
                key={pill.slug}
                type="button"
                onClick={() => setActiveTab(pill.slug)}
                className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                  active
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-border bg-card text-muted-foreground hover:bg-surface-subtle hover:text-foreground"
                }`}
              >
                {pill.name}
              </button>
            );
          })}
        </div>

        {activeTab !== "inquiries" ? (
          <div className="relative w-full sm:w-64">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search plugins..."
              className="h-9 pl-8 text-xs"
            />
          </div>
        ) : null}
      </div>

      {/* Plugin Marketplace Grid */}
      {activeTab !== "inquiries" ? (
        isLoading ? (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {[1, 2, 3, 4, 5, 6].map((n) => (
              <Skeleton key={n} className="h-56 w-full rounded-xl" />
            ))}
          </div>
        ) : isError ? (
          <Card className="border-destructive/35 bg-destructive/5">
            <CardContent className="flex flex-col items-center justify-center gap-3 py-10 text-center">
              <AlertTriangle className="h-8 w-8 text-destructive" />
              <div>
                <p className="text-sm font-semibold text-foreground">
                  Could not load integrations
                </p>
                <p className="mt-1 text-xs text-muted-foreground">
                  {error instanceof ApiError
                    ? error.message
                    : "The integrations API did not respond as expected."}
                </p>
              </div>
              <Button size="sm" variant="outline" onClick={() => refetch()} className="gap-1.5">
                <RefreshCw className="h-3.5 w-3.5" /> Retry
              </Button>
            </CardContent>
          </Card>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
            {filteredItems.map((plugin) => {
              const entitledPackages = plugin.entitled_packages ?? [];
              const enabledTenantCount = plugin.enabled_tenant_count ?? 0;
              const totalTenantCount = plugin.total_tenant_count ?? 0;
              const overrideCount = plugin.override_count ?? 0;
              const adoptionPct =
                totalTenantCount > 0
                  ? Math.round((enabledTenantCount / totalTenantCount) * 100)
                  : 0;
              return (
                <Card
                  key={plugin.slug}
                  data-testid={`platform-plugin-card-${plugin.slug}`}
                  className={`flex flex-col justify-between transition-colors ${
                    plugin.global_enabled
                      ? "border-border hover:border-border-strong"
                      : "border-border/70 bg-surface-subtle/35 opacity-85"
                  }`}
                >
                  <CardHeader className="space-y-3 pb-3">
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex items-center gap-3">
                        <PluginBrandIcon slug={plugin.slug} size="md" />
                        <div>
                          <CardTitle className="text-sm font-semibold text-foreground">
                            {plugin.name}
                          </CardTitle>
                          <p className="mt-0.5 text-[11px] uppercase tracking-wider text-muted-foreground">
                            {categories.find((c) => c.slug === plugin.category)?.name ??
                              plugin.category}
                          </p>
                        </div>
                      </div>
                      <Switch
                        checked={plugin.global_enabled}
                        disabled={!canEdit || toggleGlobalMut.isPending}
                        onCheckedChange={(checked) =>
                          toggleGlobalMut.mutate({ slug: plugin.slug, enabled: checked })
                        }
                        aria-label={`Toggle ${plugin.name} globally`}
                      />
                    </div>
                    <p className="text-xs leading-relaxed text-muted-foreground">
                      {plugin.short_description}
                    </p>
                  </CardHeader>

                  <CardContent className="space-y-3.5 pt-0">
                    {/* Status & badges */}
                    <div className="flex flex-wrap items-center gap-1.5">
                      {!plugin.global_enabled ? (
                        <PluginStateBadge
                          isEnabled={false}
                          isConfigured={false}
                          globallyDisabled
                        />
                      ) : plugin.supports_platform_config && plugin.platform_config ? (
                        <>
                          <PluginStateBadge
                            isEnabled={plugin.platform_config.is_enabled}
                            isConfigured={plugin.platform_config.is_configured}
                          />
                          <PluginModeBadge
                            isSandbox={plugin.platform_config.is_sandbox}
                            supportsSandbox={plugin.supports_sandbox}
                          />
                        </>
                      ) : (
                        <span className="inline-flex items-center gap-1 rounded-md border border-border bg-surface-subtle px-2 py-0.5 text-[11px] font-medium text-muted-foreground">
                          <Sliders className="h-3 w-3" /> Tenant-Configured
                        </span>
                      )}
                    </div>

                    {/* Plan pills & Tenant adoption */}
                    <div className="rounded-lg border border-border bg-surface-subtle/40 p-2.5 text-[11px]">
                      <div className="flex items-center justify-between">
                        <span className="text-muted-foreground">Entitled Tenants</span>
                        <span className="font-mono font-semibold text-foreground">
                          {enabledTenantCount} / {totalTenantCount} ({adoptionPct}%)
                        </span>
                      </div>
                      <div className="mt-1.5 flex flex-wrap items-center gap-1">
                        {entitledPackages.length > 0 ? (
                          entitledPackages.map((pSlug) => (
                            <span
                              key={pSlug}
                              className="rounded bg-background px-1.5 py-0.5 text-[10px] font-medium capitalize text-foreground border border-border"
                            >
                              {pSlug}
                            </span>
                          ))
                        ) : (
                          <span className="text-[10px] text-muted-foreground">
                            No plans assigned (per-tenant opt-in only)
                          </span>
                        )}
                        {overrideCount > 0 ? (
                          <span className="rounded bg-primary/10 px-1.5 py-0.5 text-[10px] font-medium text-primary">
                            {overrideCount} override
                            {overrideCount === 1 ? "" : "s"}
                          </span>
                        ) : null}
                      </div>
                    </div>

                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => setSelectedSlug(plugin.slug)}
                      className="w-full gap-1.5 text-xs"
                    >
                      <Settings2 className="h-3.5 w-3.5" />
                      Manage Access & Config
                    </Button>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        )
      ) : (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Mail className="h-4 w-4 text-primary" /> Contact & Enterprise Sales Inquiries
            </CardTitle>
          </CardHeader>
          <CardContent>
            {(inquiries?.items ?? []).length === 0 ? (
              <p className="py-8 text-center text-sm text-muted-foreground">
                No public contact inquiries submitted yet.
              </p>
            ) : (
              <div className="divide-y divide-border">
                {(inquiries?.items ?? []).map((inq) => (
                  <div key={String(inq.id)} className="flex flex-col gap-1 py-3 text-sm">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="font-semibold text-foreground">
                        {String(inq.name)} ·{" "}
                        <span className="font-normal text-muted-foreground">
                          {String(inq.email)}
                        </span>
                      </p>
                      <div className="flex items-center gap-2">
                        <StatusBadge status={String(inq.status ?? "new")} />
                        <span className="text-xs text-muted-foreground">
                          {formatDateTime(inq.created_at as string | undefined)}
                        </span>
                      </div>
                    </div>
                    <p className="text-xs text-muted-foreground">
                      {String(inq.message ?? "")}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <PlatformPluginDrawer
        slug={selectedSlug}
        canEdit={canEdit}
        onClose={() => setSelectedSlug(null)}
      />
    </div>
  );
}
