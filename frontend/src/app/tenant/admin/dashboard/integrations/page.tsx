"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  FlaskConical,
  Plug,
  RefreshCw,
  Search,
  Settings2,
  Sliders,
} from "lucide-react";
import {
  integrationsApi,
  type TenantPluginItem,
} from "@/lib/api/modules/integrations.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { KpiCard } from "@/components/dashboard/kpi-card";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { PluginBrandIcon } from "@/components/integrations/plugin-brand-icon";
import {
  PluginModeBadge,
  PluginStateBadge,
} from "@/components/integrations/plugin-status-badge";
import { TenantPluginDrawer } from "@/components/integrations/tenant-plugin-drawer";
import { formatDateTime } from "@/lib/utils/format";

const META_STUDIO_ROUTES: Record<string, string> = {
  facebook_page: "/dashboard/meta/facebook",
  instagram: "/dashboard/meta/instagram",
  threads: "/dashboard/meta/threads",
  whatsapp: "/dashboard/meta/whatsapp",
};

export default function TenantIntegrationsPage() {
  const queryClient = useQueryClient();
  const searchParams = useSearchParams();
  const initialCategory = searchParams.get("category") || "all";

  const [activeCategory, setActiveCategory] = useState(initialCategory);
  const [search, setSearch] = useState("");
  const [selectedSlug, setSelectedSlug] = useState<string | null>(null);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: queryKeys.integrations.tenantList,
    queryFn: () => integrationsApi.listTenant(),
  });

  const toggleActiveMut = useMutation({
    mutationFn: ({ slug, enabled }: { slug: string; enabled: boolean }) =>
      integrationsApi.updateTenantConfig(slug, { is_enabled: enabled }),
    onSuccess: (_, vars) => {
      toast.success(vars.enabled ? "Integration activated." : "Integration paused.");
      queryClient.invalidateQueries({ queryKey: queryKeys.integrations.tenantList });
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.config });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not update status."),
  });

  const items = useMemo(() => data?.items ?? [], [data?.items]);
  const categories = useMemo(() => data?.categories ?? [], [data?.categories]);
  const selectedPlugin: TenantPluginItem | null =
    items.find((i) => i.slug === selectedSlug) ?? null;

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return items.filter((item) => {
      if (activeCategory !== "all" && item.category !== activeCategory) return false;
      if (!q) return true;
      return (
        item.name.toLowerCase().includes(q) ||
        item.short_description.toLowerCase().includes(q)
      );
    });
  }, [items, activeCategory, search]);

  const activeCount = items.filter((i) => i.config.is_enabled && i.config.is_configured).length;
  const sandboxCount = items.filter(
    (i) => i.supports_sandbox && i.config.is_enabled && i.config.is_sandbox
  ).length;
  const setupNeededCount = items.filter(
    (i) => !i.config.is_configured
  ).length;

  return (
    <TenantPermissionGate feature="integrations" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Integrations & Services"
          description="Connect and configure third-party authentication, SMTP email, payment gateways, and courier logistics enabled for your workspace."
        />

        {/* KPI Strip */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard
            title="Available Plugins"
            value={String(items.length)}
            subtitle="Enabled for your workspace"
            icon={<Plug className="h-4 w-4 text-primary" />}
          />
          <KpiCard
            title="Connected & Active"
            value={String(activeCount)}
            subtitle="Running live in production or sandbox"
            icon={<CheckCircle2 className="h-4 w-4 text-success" />}
          />
          <KpiCard
            title="Sandbox Mode"
            value={String(sandboxCount)}
            subtitle="Active plugins in test environment"
            icon={<FlaskConical className="h-4 w-4 text-warning" />}
          />
          <KpiCard
            title="Needs Configuration"
            value={String(setupNeededCount)}
            subtitle="Ready to connect credentials"
            icon={<Sliders className="h-4 w-4 text-muted-foreground" />}
          />
        </div>

        {/* Category Pills + Search */}
        {items.length > 0 ? (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                onClick={() => setActiveCategory("all")}
                className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                  activeCategory === "all"
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-border bg-card text-muted-foreground hover:bg-surface-subtle hover:text-foreground"
                }`}
              >
                All ({items.length})
              </button>
              {categories.map((cat) => {
                const count = items.filter((i) => i.category === cat.slug).length;
                const active = activeCategory === cat.slug;
                return (
                  <button
                    key={cat.slug}
                    type="button"
                    onClick={() => setActiveCategory(cat.slug)}
                    className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                      active
                        ? "border-primary bg-primary text-primary-foreground"
                        : "border-border bg-card text-muted-foreground hover:bg-surface-subtle hover:text-foreground"
                    }`}
                  >
                    {cat.name} ({count})
                  </button>
                );
              })}
            </div>
            <div className="relative w-full sm:w-64">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search enabled services..."
                className="h-9 pl-8 text-xs"
              />
            </div>
          </div>
        ) : null}

        {/* Cards Grid */}
        {isLoading ? (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {[1, 2, 3].map((n) => (
              <Skeleton key={n} className="h-52 w-full rounded-xl" />
            ))}
          </div>
        ) : isError ? (
          <Card className="border-destructive/35 bg-destructive/5">
            <CardContent className="flex flex-col items-center justify-center gap-3 py-10 text-center">
              <AlertTriangle className="h-8 w-8 text-destructive" />
              <p className="text-sm font-semibold text-foreground">
                {error instanceof ApiError ? error.message : "Could not load integrations."}
              </p>
              <Button size="sm" variant="outline" onClick={() => refetch()} className="gap-1.5">
                <RefreshCw className="h-3.5 w-3.5" /> Retry
              </Button>
            </CardContent>
          </Card>
        ) : filtered.length === 0 ? (
          <EmptyState
            icon={Plug}
            title="No Integrations Available"
            description="No third-party plugins are currently enabled for this filter or workspace."
          />
        ) : (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
            {filtered.map((plugin) => (
              <Card
                key={plugin.slug}
                data-testid={`tenant-plugin-card-${plugin.slug}`}
                className="flex flex-col justify-between transition-colors hover:border-border-strong"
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
                      checked={plugin.config.is_enabled}
                      disabled={!plugin.can_edit || toggleActiveMut.isPending}
                      onCheckedChange={(checked) =>
                        toggleActiveMut.mutate({ slug: plugin.slug, enabled: checked })
                      }
                      aria-label={`Activate ${plugin.name}`}
                    />
                  </div>
                  <p className="text-xs leading-relaxed text-muted-foreground">
                    {plugin.short_description}
                  </p>
                </CardHeader>

                <CardContent className="space-y-3 pt-0">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <PluginStateBadge
                      isEnabled={plugin.config.is_enabled}
                      isConfigured={plugin.config.is_configured}
                    />
                    <PluginModeBadge
                      isSandbox={plugin.config.is_sandbox}
                      supportsSandbox={plugin.supports_sandbox}
                    />
                  </div>

                  {plugin.config.last_tested_at ? (
                    <p className="text-[11px] text-muted-foreground truncate">
                      Last tested {formatDateTime(plugin.config.last_tested_at)} ·{" "}
                      <span
                        className={
                          plugin.config.last_test_status === "success"
                            ? "text-success"
                            : "text-destructive"
                        }
                      >
                        {plugin.config.last_test_status === "success" ? "Healthy" : "Failed"}
                      </span>
                    </p>
                  ) : (
                    <p className="text-[11px] text-muted-foreground">
                      Encrypted credentials · Not tested yet
                    </p>
                  )}

                  {/* Compact Live Preview strip for connected Meta channels */}
                  {META_STUDIO_ROUTES[plugin.slug] &&
                  plugin.config.is_configured &&
                  plugin.config.public_config?.profile_snapshot &&
                  typeof plugin.config.public_config.profile_snapshot === "object" ? (
                    (() => {
                      const snap = plugin.config.public_config.profile_snapshot as Record<
                        string,
                        unknown
                      >;
                      const avatar = String(
                        snap.picture_url ||
                          snap.profile_picture_url ||
                          snap.threads_profile_picture_url ||
                          ""
                      );
                      const title = String(
                        snap.name || snap.verified_name || snap.username || plugin.name
                      );
                      const subtitle = String(
                        snap.display_phone_number ||
                          (snap.username ? `@${snap.username}` : "") ||
                          snap.category ||
                          "Connected"
                      );
                      return (
                        <div className="flex items-center gap-2.5 rounded-lg border border-border bg-surface-subtle/50 p-2">
                          {avatar ? (
                            <img
                              src={avatar}
                              alt={title}
                              className="h-8 w-8 rounded-full border border-border object-cover shrink-0"
                            />
                          ) : null}
                          <div className="min-w-0 flex-1">
                            <p className="truncate text-xs font-semibold text-foreground">
                              {title}
                            </p>
                            <p className="truncate text-[10px] text-muted-foreground">
                              {subtitle}
                              {snap.followers_count !== undefined
                                ? ` · ${Number(snap.followers_count).toLocaleString()} followers`
                                : ""}
                            </p>
                          </div>
                        </div>
                      );
                    })()
                  ) : null}

                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      variant={plugin.config.is_configured ? "outline" : "default"}
                      onClick={() => setSelectedSlug(plugin.slug)}
                      className="flex-1 gap-1.5 text-xs"
                    >
                      <Settings2 className="h-3.5 w-3.5" />
                      {plugin.config.is_configured ? "Manage Settings" : "Configure"}
                    </Button>
                    {META_STUDIO_ROUTES[plugin.slug] ? (
                      <Link
                        href={META_STUDIO_ROUTES[plugin.slug]!}
                        className="inline-flex h-8 items-center gap-1 rounded-md bg-primary px-2.5 text-xs font-medium text-primary-foreground hover:bg-primary/90 shrink-0"
                      >
                        Studio <ExternalLink className="h-3 w-3" />
                      </Link>
                    ) : null}
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}

        <TenantPluginDrawer
          plugin={selectedPlugin}
          onClose={() => setSelectedSlug(null)}
        />
      </div>
    </TenantPermissionGate>
  );
}
