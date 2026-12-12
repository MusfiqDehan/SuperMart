"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Activity,
  Building2,
  CheckSquare,
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
  GitBranch,
  History,
  Settings2,
  ShieldCheck,
} from "lucide-react";
import {
  platformApi,
  type PlatformFeatureRecord,
  type TenantFeatureOverrideValue,
} from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { PlatformPermissionGate } from "@/components/dashboard/permission-gate";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { Dialog } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDateTime } from "@/lib/utils/format";

function describeOverride(val: TenantFeatureOverrideValue | undefined): "inherit" | "enable" | "disable" {
  if (val === undefined || val === null) return "inherit";
  if (typeof val === "boolean") return val ? "enable" : "disable";
  if (typeof val === "object") {
    if (val.force_enable || val.enabled) return "enable";
    return "disable";
  }
  return "inherit";
}

export default function PlatformFeatureManagementPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [onlyGated, setOnlyGated] = useState(true);
  const [selectedKeys, setSelectedKeys] = useState<string[]>([]);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(15);

  const [configTarget, setConfigTarget] = useState<PlatformFeatureRecord | null>(null);
  const [configJson, setConfigJson] = useState("{}");
  const [depsText, setDepsText] = useState("");

  const [usageTarget, setUsageTarget] = useState<PlatformFeatureRecord | null>(null);
  const [tenantModalFeature, setTenantModalFeature] = useState<PlatformFeatureRecord | null>(null);
  const [selectedTenantId, setSelectedTenantId] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.platform.features(),
    queryFn: () => platformApi.listFeatures(),
  });

  const { data: tenantsData } = useQuery({
    queryKey: queryKeys.platform.tenants({ page_size: 100 }),
    queryFn: () => platformApi.listTenants({ page_size: 100 }),
    enabled: Boolean(tenantModalFeature),
  });

  const { data: tenantSnapshot, isLoading: snapshotLoading } = useQuery({
    queryKey: queryKeys.platform.tenantFeatures(selectedTenantId),
    queryFn: () => platformApi.getTenantFeatureSnapshot(selectedTenantId),
    enabled: Boolean(tenantModalFeature && selectedTenantId),
  });

  const { data: usageData, isLoading: usageLoading } = useQuery({
    queryKey: queryKeys.platform.featureUsage(usageTarget?.key ?? ""),
    queryFn: () => platformApi.getFeatureUsage(usageTarget!.key),
    enabled: Boolean(usageTarget),
  });

  const toggleMutation = useMutation({
    mutationFn: ({ key, is_enabled }: { key: string; is_enabled: boolean }) =>
      platformApi.updateFeature(key, { is_enabled }),
    onSuccess: () => {
      toast.success("Global feature availability updated.");
      queryClient.invalidateQueries({ queryKey: ["platform", "features"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Update failed."),
  });

  const bulkMutation = useMutation({
    mutationFn: (is_enabled: boolean) =>
      platformApi.bulkUpdateFeatures({ keys: selectedKeys, is_enabled }),
    onSuccess: (res, is_enabled) => {
      toast.success(
        `${res.updated_count} feature(s) ${is_enabled ? "enabled" : "disabled"} globally.`
      );
      setSelectedKeys([]);
      queryClient.invalidateQueries({ queryKey: ["platform", "features"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Bulk update failed."),
  });

  const saveConfigMutation = useMutation({
    mutationFn: () => {
      if (!configTarget) throw new Error("No target");
      let parsed: Record<string, unknown> = {};
      try {
        parsed = JSON.parse(configJson || "{}");
      } catch {
        throw new ApiError("Default configuration must be valid JSON.", 400);
      }
      const deps = depsText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      return platformApi.updateFeature(configTarget.key, {
        default_config: parsed,
        dependencies: deps,
      });
    },
    onSuccess: () => {
      toast.success("Feature configuration & dependencies saved.");
      setConfigTarget(null);
      queryClient.invalidateQueries({ queryKey: ["platform", "features"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not save config."),
  });

  const tenantOverrideMutation = useMutation({
    mutationFn: ({
      tenantId,
      featureKey,
      mode,
    }: {
      tenantId: string;
      featureKey: string;
      mode: "inherit" | "enable" | "disable";
    }) => {
      const value: TenantFeatureOverrideValue =
        mode === "inherit"
          ? null
          : mode === "enable"
          ? { enabled: true, force_enable: true }
          : false;
      return platformApi.patchTenantFeatureOverrides(tenantId, { [featureKey]: value });
    },
    onSuccess: (_, vars) => {
      toast.success(
        vars.mode === "inherit"
          ? "Reverted tenant to purchased package entitlement."
          : vars.mode === "enable"
          ? "Feature enabled for tenant."
          : "Feature disabled for tenant."
      );
      queryClient.invalidateQueries({
        queryKey: queryKeys.platform.tenantFeatures(vars.tenantId),
      });
      queryClient.invalidateQueries({ queryKey: ["platform", "features"] });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not update tenant override."),
  });

  const allFeatures = useMemo(() => data?.items ?? [], [data?.items]);
  const categories = useMemo(
    () => Array.from(new Set(allFeatures.map((f) => f.category || "General"))).sort(),
    [allFeatures]
  );

  const features = useMemo(() => {
    return allFeatures.filter((f) => {
      if (onlyGated && !f.is_package_gated) return false;
      if (categoryFilter && (f.category || "General") !== categoryFilter) return false;
      if (!search.trim()) return true;
      const q = search.toLowerCase();
      return (
        f.name.toLowerCase().includes(q) ||
        f.key.toLowerCase().includes(q) ||
        (f.category ?? "").toLowerCase().includes(q)
      );
    });
  }, [allFeatures, categoryFilter, onlyGated, search]);

  const totalPages = Math.max(1, Math.ceil(features.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pagedFeatures = useMemo(() => {
    const start = (safePage - 1) * pageSize;
    return features.slice(start, start + pageSize);
  }, [features, safePage, pageSize]);

  const toggleSelect = (key: string) =>
    setSelectedKeys((prev) =>
      prev.includes(key) ? prev.filter((x) => x !== key) : [...prev, key]
    );

  const currentModalOverrideMode = tenantModalFeature
    ? describeOverride(tenantSnapshot?.overrides?.[tenantModalFeature.key])
    : "inherit";
  const currentModalInPackage = tenantModalFeature
    ? (tenantSnapshot?.package_features ?? []).includes(tenantModalFeature.key)
    : false;
  const currentModalEffective = tenantModalFeature
    ? (tenantSnapshot?.effective_features ?? []).includes(tenantModalFeature.key)
    : false;

  return (
    <PlatformPermissionGate moduleKey="platform.features" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Feature Management"
          description="All built-in platform features are synced from code. Tenants receive features from their purchased package, and you can enable or disable any feature globally or for any specific tenant."
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <Link href="/platform/plans">
                <Button variant="outline" size="sm">
                  Package Entitlements
                </Button>
              </Link>
              <Link href="/platform/audit-logs">
                <Button variant="outline" size="sm" className="gap-1.5">
                  <History className="h-3.5 w-3.5" /> Change History
                </Button>
              </Link>
              <Link href="/platform/features">
                <Button variant="outline" size="sm">
                  Canonical Registry
                </Button>
              </Link>
            </div>
          }
        />

        {/* 4-Layer Architecture Summary */}
        <div className="grid gap-3 rounded-xl border border-border bg-card p-4 sm:grid-cols-4">
          {[
            { step: "1. Canonical Registry", desc: "All built-in features synced from backend code (no ad-hoc creation)." },
            { step: "2. Purchased Package", desc: "Tenants automatically unlock features included in their plan." },
            { step: "3. Per-Tenant Override", desc: "Enable or disable any feature for any specific tenant instantly." },
            { step: "4. Role Permission", desc: "Tenant staff still require role-level view/edit/full access." },
          ].map((item) => (
            <div key={item.step} className="rounded-lg bg-surface-subtle p-3">
              <p className="text-xs font-semibold text-foreground">{item.step}</p>
              <p className="mt-1 text-xs text-muted-foreground">{item.desc}</p>
            </div>
          ))}
        </div>

        {/* Search, Filter & Bulk Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter features by name or key..."
              className="w-64"
            />
            <Select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="w-44"
              aria-label="Filter by category"
            >
              <option value="">All Categories</option>
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </Select>
            <label className="flex items-center gap-2 rounded-lg border border-border bg-card px-3 py-2 text-xs font-medium text-foreground">
              <input
                type="checkbox"
                checked={onlyGated}
                onChange={(e) => setOnlyGated(e.target.checked)}
              />
              API-Gated Only ({allFeatures.filter((f) => f.is_package_gated).length} /{" "}
              {allFeatures.length})
            </label>
          </div>

          {selectedKeys.length > 0 ? (
            <div className="flex items-center gap-2 rounded-lg border border-primary/30 bg-primary-soft px-3 py-1.5">
              <CheckSquare className="h-4 w-4 text-primary" />
              <span className="text-xs font-semibold text-primary">
                {selectedKeys.length} selected
              </span>
              <Button
                size="sm"
                onClick={() => bulkMutation.mutate(true)}
                disabled={bulkMutation.isPending}
              >
                Enable Globally
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() => bulkMutation.mutate(false)}
                disabled={bulkMutation.isPending}
              >
                Disable Globally
              </Button>
            </div>
          ) : null}
        </div>

        {/* Centralized Feature Management Table */}
        <div className="overflow-x-auto rounded-xl border border-border bg-card">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-surface-subtle text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              <tr>
                <th className="w-10 px-4 py-3">
                  <input
                    type="checkbox"
                    aria-label="Select all features"
                    checked={
                      features.length > 0 &&
                      selectedKeys.length === features.filter((f) => !f.is_core_locked).length
                    }
                    onChange={(e) =>
                      setSelectedKeys(
                        e.target.checked
                          ? features.filter((f) => !f.is_core_locked).map((f) => f.key)
                          : []
                      )
                    }
                  />
                </th>
                <th className="px-4 py-3">Feature</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Included Plans</th>
                <th className="px-4 py-3">Global Status</th>
                <th className="px-4 py-3">Tenant Overrides</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {isLoading ? (
                Array.from({ length: 6 }).map((_, i) => (
                  <tr key={i}>
                    <td colSpan={7} className="px-4 py-3">
                      <Skeleton className="h-8 w-full" />
                    </td>
                  </tr>
                ))
              ) : features.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-sm text-muted-foreground">
                    No features match your filter.
                  </td>
                </tr>
              ) : (
                pagedFeatures.map((feat) => (
                  <tr key={feat.key} className="hover:bg-surface-subtle/50">
                    <td className="px-4 py-3">
                      <input
                        type="checkbox"
                        disabled={Boolean(feat.is_core_locked)}
                        checked={selectedKeys.includes(feat.key)}
                        onChange={() => toggleSelect(feat.key)}
                        aria-label={`Select ${feat.name}`}
                      />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-foreground">{feat.name}</span>
                        {feat.is_package_gated ? (
                          <Badge variant="outline" className="gap-1 text-[10px]">
                            <ShieldCheck className="h-3 w-3 text-primary" />
                            Gated
                          </Badge>
                        ) : null}
                        {feat.is_core_locked ? (
                          <Badge variant="secondary" className="text-[10px]">
                            Core
                          </Badge>
                        ) : null}
                      </div>
                      <p className="font-mono text-xs text-muted-foreground">{feat.key}</p>
                      {(feat.dependencies ?? []).length > 0 ? (
                        <div className="mt-1 flex flex-wrap gap-1">
                          {(feat.dependencies ?? []).map((d) => (
                            <Badge key={d} variant="outline" className="font-mono text-[10px]">
                              <GitBranch className="mr-1 h-2.5 w-2.5" />
                              {d}
                            </Badge>
                          ))}
                        </div>
                      ) : null}
                    </td>
                    <td className="px-4 py-3 text-xs text-muted-foreground">
                      {feat.category || "General"}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        {(feat.plan_slugs ?? []).length > 0 ? (
                          (feat.plan_slugs ?? []).map((slug) => (
                            <Badge key={slug} variant="default" className="text-[10px] capitalize">
                              {slug}
                            </Badge>
                          ))
                        ) : (
                          <span className="text-xs text-muted-foreground">None</span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <Switch
                          checked={feat.is_enabled !== false}
                          disabled={Boolean(feat.is_core_locked) || toggleMutation.isPending}
                          onCheckedChange={(checked) =>
                            toggleMutation.mutate({ key: feat.key, is_enabled: checked })
                          }
                          aria-label={`Toggle ${feat.name} globally`}
                        />
                        <span className="text-xs font-medium text-muted-foreground">
                          {feat.is_enabled !== false ? "Enabled" : "Disabled"}
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <span className="font-mono text-xs text-foreground">
                        {feat.override_count ?? 0} tenant(s)
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="flex items-center justify-end gap-1">
                        <Button
                          size="sm"
                          variant="default"
                          className="gap-1"
                          onClick={() => setTenantModalFeature(feat)}
                        >
                          <Building2 className="h-3.5 w-3.5" /> Tenant Access
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          className="gap-1"
                          onClick={() => setUsageTarget(feat)}
                        >
                          <Activity className="h-3.5 w-3.5" /> Usage
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          className="gap-1"
                          onClick={() => {
                            setConfigTarget(feat);
                            setConfigJson(JSON.stringify(feat.default_config ?? {}, null, 2));
                            setDepsText((feat.dependencies ?? []).join(", "));
                          }}
                        >
                          <Settings2 className="h-3.5 w-3.5" /> Config
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>

          {!isLoading && features.length > 0 ? (
            <div className="flex flex-col gap-3 border-t border-border bg-muted/25 px-4 py-2.5 text-xs sm:flex-row sm:items-center sm:justify-between">
              <div className="flex flex-wrap items-center gap-3 text-muted-foreground">
                <span className="tabular-nums">
                  Showing{" "}
                  <strong className="font-semibold text-foreground">
                    {(safePage - 1) * pageSize + 1}–
                    {Math.min(features.length, safePage * pageSize)}
                  </strong>{" "}
                  of{" "}
                  <strong className="font-semibold text-foreground">{features.length}</strong>
                </span>
                <label className="inline-flex items-center gap-1.5">
                  <span>Rows</span>
                  <select
                    aria-label="Features per page"
                    value={pageSize}
                    onChange={(e) => {
                      setPageSize(Number(e.target.value));
                      setPage(1);
                    }}
                    className="h-7 rounded-md border border-border bg-card px-2 text-xs font-medium text-foreground outline-none focus:border-primary"
                  >
                    {[15, 25, 50].map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <div className="flex items-center gap-1.5">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-8 px-2"
                  disabled={safePage <= 1}
                  onClick={() => setPage(1)}
                  aria-label="First page"
                >
                  <ChevronsLeft className="h-3.5 w-3.5" />
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-8 gap-1 px-2.5"
                  disabled={safePage <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  <ChevronLeft className="h-3.5 w-3.5" /> Prev
                </Button>
                <span className="inline-flex h-8 min-w-[5.5rem] items-center justify-center rounded-md border border-border bg-card px-2.5 font-medium text-foreground tabular-nums">
                  Page {safePage} / {totalPages}
                </span>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-8 gap-1 px-2.5"
                  disabled={safePage >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                >
                  Next <ChevronRight className="h-3.5 w-3.5" />
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-8 px-2"
                  disabled={safePage >= totalPages}
                  onClick={() => setPage(totalPages)}
                  aria-label="Last page"
                >
                  <ChevronsRight className="h-3.5 w-3.5" />
                </Button>
              </div>
            </div>
          ) : null}
        </div>

        {/* Per-Tenant Override Modal directly from Feature Management */}
        <Dialog
          open={Boolean(tenantModalFeature)}
          onClose={() => setTenantModalFeature(null)}
          title={`Tenant Access — ${tenantModalFeature?.name ?? ""}`}
          description={`Enable, disable, or inherit from purchased package for feature "${tenantModalFeature?.key ?? ""}"`}
        >
          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="fm-tenant-select">Select Tenant</Label>
              <Select
                id="fm-tenant-select"
                value={selectedTenantId}
                onChange={(e) => setSelectedTenantId(e.target.value)}
              >
                <option value="">Choose a tenant...</option>
                {(tenantsData?.items ?? []).map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} ({t.primary_domain || t.slug})
                  </option>
                ))}
              </Select>
            </div>

            {selectedTenantId && tenantModalFeature ? (
              snapshotLoading ? (
                <Skeleton className="h-24 w-full" />
              ) : (
                <div className="space-y-4 rounded-xl border border-border bg-surface-subtle p-4 text-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="text-xs text-muted-foreground">Purchased Package</p>
                      <div className="mt-1 flex items-center gap-2">
                        <Badge variant={currentModalInPackage ? "success" : "outline"}>
                          {currentModalInPackage ? "Included in Plan" : "Not in Plan"}
                        </Badge>
                        {tenantSnapshot?.plan ? (
                          <span className="font-mono text-xs capitalize text-muted-foreground">
                            ({tenantSnapshot.plan})
                          </span>
                        ) : null}
                      </div>
                    </div>
                    <div className="text-right">
                      <p className="text-xs text-muted-foreground">Effective Status</p>
                      <Badge
                        className="mt-1"
                        variant={currentModalEffective ? "success" : "destructive"}
                      >
                        {currentModalEffective ? "Enabled" : "Disabled"}
                      </Badge>
                    </div>
                  </div>

                  <div className="space-y-1.5 border-t border-border pt-3">
                    <p className="text-xs font-semibold text-foreground">Per-Tenant Override</p>
                    <div className="grid grid-cols-3 gap-2">
                      {(
                        [
                          ["inherit", "Inherit Plan"],
                          ["enable", "Enable"],
                          ["disable", "Disable"],
                        ] as const
                      ).map(([mode, label]) => (
                        <Button
                          key={mode}
                          size="sm"
                          variant={currentModalOverrideMode === mode ? "default" : "outline"}
                          disabled={tenantOverrideMutation.isPending}
                          onClick={() =>
                            tenantOverrideMutation.mutate({
                              tenantId: selectedTenantId,
                              featureKey: tenantModalFeature.key,
                              mode,
                            })
                          }
                        >
                          {label}
                        </Button>
                      ))}
                    </div>
                  </div>
                </div>
              )
            ) : null}

            <div className="flex justify-end">
              <Button variant="outline" onClick={() => setTenantModalFeature(null)}>
                Done
              </Button>
            </div>
          </div>
        </Dialog>

        {/* Configure Feature Dialog */}
        <Dialog
          open={Boolean(configTarget)}
          onClose={() => setConfigTarget(null)}
          title={`Configure ${configTarget?.name ?? ""}`}
          description={`Canonical feature key: ${configTarget?.key ?? ""}`}
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              saveConfigMutation.mutate();
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <Label htmlFor="feat-deps">Prerequisite Feature Keys (comma-separated)</Label>
              <Input
                id="feat-deps"
                value={depsText}
                onChange={(e) => setDepsText(e.target.value)}
                placeholder="inventory, products"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="feat-config">Default Configuration (JSON)</Label>
              <Textarea
                id="feat-config"
                rows={6}
                className="font-mono text-xs"
                value={configJson}
                onChange={(e) => setConfigJson(e.target.value)}
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setConfigTarget(null)}>
                Cancel
              </Button>
              <Button type="submit" disabled={saveConfigMutation.isPending}>
                Save Configuration
              </Button>
            </div>
          </form>
        </Dialog>

        {/* Feature Usage Modal */}
        <Dialog
          open={Boolean(usageTarget)}
          onClose={() => setUsageTarget(null)}
          title={`Feature Usage — ${usageTarget?.name ?? ""}`}
          description={`Plans, tenant overrides, and audit history for "${usageTarget?.key ?? ""}"`}
          maxWidthClass="max-w-xl"
        >
          {usageLoading ? (
            <Skeleton className="h-32 w-full" />
          ) : (
            <div className="space-y-4 text-sm">
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-lg border border-border bg-surface-subtle p-3">
                  <p className="text-xs text-muted-foreground">Included in Plans</p>
                  <p className="mt-1 font-heading text-2xl font-bold">
                    {usageData?.plans?.length ?? 0}
                  </p>
                </div>
                <div className="rounded-lg border border-border bg-surface-subtle p-3">
                  <p className="text-xs text-muted-foreground">Tenant Overrides</p>
                  <p className="mt-1 font-heading text-2xl font-bold">
                    {usageData?.tenant_overrides?.length ?? 0}
                  </p>
                </div>
              </div>

              {(usageData?.plans ?? []).length > 0 ? (
                <div>
                  <p className="mb-1.5 text-xs font-semibold text-muted-foreground">Plans</p>
                  <div className="flex flex-wrap gap-1.5">
                    {(usageData?.plans ?? []).map((p) => (
                      <Badge key={p.id} variant="success">
                        {p.name}
                      </Badge>
                    ))}
                  </div>
                </div>
              ) : null}

              {(usageData?.tenant_overrides ?? []).length > 0 ? (
                <div>
                  <p className="mb-1.5 text-xs font-semibold text-muted-foreground">
                    Active Tenant Overrides
                  </p>
                  <div className="max-h-36 divide-y divide-border overflow-y-auto rounded-lg border border-border">
                    {(usageData?.tenant_overrides ?? []).map((ov) => (
                      <div
                        key={ov.tenant_id}
                        className="flex items-center justify-between px-3 py-2 text-xs"
                      >
                        <Link
                          href={`/platform/tenants/${ov.tenant_id}`}
                          className="font-medium text-primary hover:underline"
                        >
                          {ov.tenant_name}
                        </Link>
                        <Badge
                          variant={
                            describeOverride(ov.override) === "enable" ? "success" : "destructive"
                          }
                        >
                          {describeOverride(ov.override) === "enable" ? "Enabled" : "Disabled"}
                        </Badge>
                      </div>
                    ))}
                  </div>
                </div>
              ) : null}

              {(usageData?.history ?? []).length > 0 ? (
                <div>
                  <p className="mb-1.5 text-xs font-semibold text-muted-foreground">
                    Recent Changes
                  </p>
                  <div className="max-h-32 divide-y divide-border overflow-y-auto rounded-lg border border-border">
                    {(usageData?.history ?? []).slice(0, 5).map((h) => (
                      <div key={h.id} className="flex justify-between px-3 py-1.5 text-xs">
                        <span className="font-mono text-foreground">{h.action}</span>
                        <span className="text-muted-foreground">
                          {formatDateTime(h.created_at)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              ) : null}

              <div className="flex justify-end">
                <Button variant="outline" onClick={() => setUsageTarget(null)}>
                  Close
                </Button>
              </div>
            </div>
          )}
        </Dialog>
      </div>
    </PlatformPermissionGate>
  );
}
